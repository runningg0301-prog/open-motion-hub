"""Run via blender -b --factory-startup --disable-autoexec -P tools/blender_assets.py"""
import bpy,json,math,os
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
catalog=json.loads((root/'Data/catalog.json').read_text())
groups={l.split(':')[1]:l.split(':')[0] for l in (root/'Blender/blender_assets.cats.txt').read_text().splitlines() if ':' in l}
for code,initial in [('Q','Q046'),('R','R073'),('P','P029')]:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 sc=bpy.context.scene;sc.render.fps=30;sc.render.fps_base=1
 files=[a for a in catalog if a['id'].startswith(code)]
 bpy.ops.import_scene.gltf(filepath=str(root/'Sources'/(files[0]['key']+'.glb')),bone_heuristic='BLENDER')
 rig=next(o for o in sc.objects if o.type=='ARMATURE')
 for o in list(sc.objects):
  if o.name in {'Knife','Knife_Offhand','1H_Crossbow','2H_Crossbow','Throwable'}:bpy.data.objects.remove(o,do_unlink=True)
 ad=rig.animation_data
 for tr in list(ad.nla_tracks):ad.nla_tracks.remove(tr)
 ad.action=None
 assert len(files)==len(bpy.data.actions)
 for entry in files:
  a=bpy.data.actions[entry['en']];a.name=entry['id']+' '+entry['cn']+' | '+entry['en'];a.use_fake_user=True
  a.asset_mark();a.asset_data.description=entry['en']+' · '+entry['rig']+' · '+entry['licence']
  a.asset_data.author='Quaternius' if code=='Q' else 'Kay Lousberg'
  a.asset_data.catalog_id=groups[code+' '+entry['rig']+'/'+entry['category']]
  for tag in [entry['rig'],entry['category'],entry['id'],entry['en'],'CC0']:a.asset_data.tags.new(tag)
  a['source']=entry['url'];a['motion_id']=entry['id']
  im=bpy.data.images.load(str(root/'Data/thumbs'/(entry['id']+'.webp')))
  preview=a.preview_ensure()
  preview.image_size=im.size[:];preview.image_pixels_float=im.pixels[:]
  bpy.data.images.remove(im)
  if entry['id']==initial:chosen=a
 rig.name=code+' '+files[0]['rig'];ad.action=chosen;ad.action_slot=chosen.slots[0]
 sc.frame_start=0;sc.frame_end=round(chosen.frame_range[1]);sc.frame_set(0)
 bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
 for area in bpy.context.screen.areas:
  if area.type=='VIEW_3D':
   s=area.spaces.active;s.overlay.show_overlays=False;s.shading.color_type='TEXTURE' if code=='R' else 'MATERIAL'
   s.region_3d.view_distance=3.6;s.region_3d.view_location=(0,0,0.9);s.region_3d.view_rotation=Vector((-.55,1,-.23)).to_track_quat('-Z','Y')
  if area.type=='DOPESHEET_EDITOR':area.ui_type='DOPESHEET';area.spaces.active.mode='ACTION'
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(root/'Blender'/(code+'.blend')),compress=True)
