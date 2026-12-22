"""Run in Blender. import_manifest() adds independent rigs and never saves a live scene."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile

import bpy
from mathutils import Vector


def verified_clips(manifest):
    src = Path(manifest).resolve()
    doc = json.loads(src.read_text(encoding="utf-8"))
    if doc.get("version") != 1 or not 1 <= len(doc["clips"]) <= 2:
        raise ValueError("Unsupported motion manifest")
    paths = []
    for a in doc["clips"]:
        path = (src.parent / a["file"]).resolve()
        if path.parent != src.parent or path.suffix != "." + a["format"]:
            raise ValueError("Invalid motion path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != a["sha256"]:
            raise ValueError("SHA-256 mismatch for " + a["id"])
        paths.append((a, path))
    return paths


def retime_fbx(action, factor):
    """The FBX operator may change scene FPS. Preserve seconds in the host scene."""
    if math.isclose(factor, 1, rel_tol=1e-6):
        return
    if hasattr(action, "layers"):
        curves = (c for layer in action.layers for strip in layer.strips
                  for bag in strip.channelbags for c in bag.fcurves)
    else:
        curves = action.fcurves
    origin = action.frame_range[0]
    for curve in curves:
        for p in curve.keyframe_points:
            x, left, right = p.co.x, p.handle_left.x, p.handle_right.x
            p.co.x = origin + (x - origin) * factor
            p.handle_left.x = origin + (left - origin) * factor
            p.handle_right.x = origin + (right - origin) * factor
        curve.update()


def load_clip(a, path):
    scene = bpy.context.scene
    before = set(bpy.data.objects)
    fps = scene.render.fps / scene.render.fps_base
    if a["format"] == "bvh":
        up = a.get("axis", "Y")
        result = bpy.ops.import_anim.bvh(
            filepath=str(path), axis_up=up, axis_forward="Y" if up == "Z" else "-Z",
            global_scale=a["scale"], frame_start=1, use_fps_scale=True,
            update_scene_fps=False, update_scene_duration=False)
    elif a["format"] == "fbx":
        result = bpy.ops.import_scene.fbx(filepath=str(path), use_image_search=False, use_anim=True)
    elif a["format"] == "glb":
        result = bpy.ops.import_scene.gltf(filepath=str(path), bone_heuristic="BLENDER")
    else:
        raise ValueError(a["format"])
    arms = [ob for ob in scene.objects if ob not in before and ob.type == "ARMATURE"]
    if "FINISHED" not in result or len(arms) != 1:
        raise RuntimeError("Expected one new armature for " + a["id"])
    arm = arms[0]
    action = arm.animation_data and arm.animation_data.action
    if not action or not len(arm.pose.bones):
        raise RuntimeError("No active action or bones for " + a["id"])
    if a["format"] == "fbx":
        imported_fps = scene.render.fps / scene.render.fps_base
        retime_fbx(action, fps / imported_fps)
    arm.name = a["id"] + " " + a["cn"]
    action.name = arm.name
    arm["motion_hub_id"] = a["id"]
    arm["motion_hub_source"] = a["url"]
    arm["motion_hub_license"] = a["licence"]
    arm["motion_hub_credit"] = a.get("attribution", "")
    arm["motion_hub_sha256"] = a["sha256"]
    start, end = map(float, action.frame_range)
    if not a["pose"] and end <= start:
        raise RuntimeError("Empty action for " + a["id"])
    ratio = (end - start) / max(1, a["frames"] - 1)
    lo = start + ratio * a.get("cut_in", 0)
    hi = start + ratio * a.get("cut_out", a["frames"] - 1)
    info = dict(source_seconds=a["seconds"], id=a["id"], armature=arm.name, action=action.name, bones=len(arm.pose.bones),
                frames=[round(start, 4), round(end, 4)], playback=[round(lo), round(hi)],
                seconds=round((end - start) / fps, 4), fps=fps,
                licence=a["licence"], source=a["url"], pose=a["pose"])
    return arm, info


def import_manifest(manifest):
    """Validate all paths before touching the scene. Keep existing rigs and timeline."""
    if bpy.context.mode != "OBJECT":
        raise RuntimeError("Please switch Blender to Object Mode first")
    clips = verified_clips(manifest)
    scene = bpy.context.scene
    old = (scene.frame_start, scene.frame_end, scene.frame_current, scene.frame_subframe,
           scene.render.fps, scene.render.fps_base)
    before = set(bpy.data.objects)
    try:
        return [load_clip(a, p)[1] for a, p in clips]
    except Exception:
        for ob in set(bpy.data.objects) - before:
            bpy.data.objects.remove(ob, do_unlink=True)
        raise
    finally:
        scene.frame_start, scene.frame_end = old[:2]
        scene.render.fps, scene.render.fps_base = old[4:]
        scene.frame_set(old[2], subframe=old[3])


def verify(reports):
    scene = bpy.context.scene
    for r in reports:
        arm = scene.objects[r["armature"]]
        if arm.animation_data.action.name != r["action"] or arm["motion_hub_id"] != r["id"]:
            raise RuntimeError("Action binding failed")
        start, end = arm.animation_data.action.frame_range
        r["fps"] = scene.render.fps / scene.render.fps_base
        r["seconds"] = round((end - start) / r["fps"], 4)
        if not r["pose"] and abs(r["seconds"] - r["source_seconds"]) > max(.05, 1 / r["fps"]):
            raise RuntimeError("Unexpected playback duration for " + r["id"])
        first = None
        delta = 0
        for step in (0, .09, .24, .43, .63, .85, 1):
            f = start + step * (end - start)
            scene.frame_set(math.floor(f), subframe=f-math.floor(f))
            values = [x for b in arm.pose.bones for line in (arm.matrix_world @ b.matrix) for x in line]
            if not all(map(math.isfinite, values)):
                raise RuntimeError("Non-finite transform")
            if first is None:
                first = values
            delta = max(delta, max(abs(x-y) for x, y in zip(first, values)))
        r["motion_detected"] = delta > 1e-6
        if not r["pose"] and not r["motion_detected"]:
            raise RuntimeError("No pose change detected for " + r["id"])


def frame_new_scene(reports):
    scene = bpy.context.scene
    scene.frame_start = min(r["playback"][0] for r in reports)
    scene.frame_end = max(scene.frame_start + 1, max(r["playback"][1] for r in reports))
    scene.frame_set(scene.frame_start)
    points = []
    for r in reports:
        arm = scene.objects[r["armature"]]
        arm.show_in_front = True
        arm.data.display_type = "STICK" if arm.children else "OCTAHEDRAL"
        points.extend(arm.matrix_world @ b.head for b in arm.pose.bones)
    lower = Vector(min(p[i] for p in points) for i in range(3))
    upper = Vector(max(p[i] for p in points) for i in range(3))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active.region_3d
                view.view_location = (lower + upper) * .5
                view.view_distance = max(2, (upper-lower).length * 1.7)


def main(manifest, target, report, project=None):
    if not bpy.app.background:
        raise RuntimeError("Batch mode requires background Blender")
    output = Path(target)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if project:
        bpy.ops.wm.open_mainfile(filepath=project, use_scripts=False, load_ui=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        # Keep high-frequency data in new scenes. Copies use their original frame rate.
        first = json.loads(Path(manifest).read_text(encoding="utf-8"))["clips"][0]
        if first["format"] == "fbx":
            bpy.context.scene.render.fps = round(first["fps"])
    reports = import_manifest(manifest)
    if not project:
        frame_new_scene(reports)
    # Save beside the destination so existing // relative paths resolve after the copy.
    with tempfile.NamedTemporaryFile(suffix=".blend", dir=output.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        bpy.context.preferences.filepaths.save_version = 0
        if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(temp), compress=True):
            raise RuntimeError("Save failed")
        bpy.ops.wm.open_mainfile(filepath=str(temp), use_scripts=False, load_ui=False)
        verify(reports)
        with temp.open("rb") as src, output.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    finally:
        temp.unlink(missing_ok=True)
    result = {"blend": str(output), "reopened": True, "blender": bpy.app.version_string,
              "imports": reports}
    Path(report).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--")+1:])
