---
name: motion-hub
description: "Search Open Motion Hub for Chinese or English human motion requests, verify and download BVH, FBX or GLB clips, and import single or paired motions into Blender. 用于用户提供 runningg0301-prog/open-motion-hub 链接、要求查找人物动作、动捕素材、下载动作或导入 Blender 时。"
---

# Motion Hub

Read the request in context. If the user supplied only the repository URL with no prior action brief, ask briefly which movement they want and whether to import it. Do not choose a random motion or install anything globally. For a clear import request, proceed from search to a verified output without asking the user to run the steps.

## Locate the client

Use the directory containing this SKILL.md as the skill root. In a checkout it is `skills/motion-hub/`. If only a URL is available, download the [portable skill ZIP](https://github.com/runningg0301-prog/open-motion-hub/releases/download/motion-hub-skill-v1.0.0/motion-hub.zip) into a fresh workspace directory, inspect the files and extract it. A full checkout is optional. Use Python 3.10+ and curl. No pip packages, account, server or permanent installation are needed. Respect the host's tool permissions.

Examples below use paths relative to the skill root. Run from the user's workspace with an absolute script path and explicit output paths when the skill is installed elsewhere.

## Select the motion

Run `python3 scripts/motion.py search "拾取箱子" --limit 5`. Use short phrases, English labels, or exact IDs. The catalog uses all query terms together. If there are no matches, try synonyms or remove less important terms without losing the core action. Never substitute an unrelated clip. Useful filters include `--source ACCAD`, `--format bvh`, `--min-seconds 2`, `--max-seconds 10`, and `--poses` for static poses. For "弯腰捡东西" try "弯腰 拾取". Do not pass an entire conversational sentence as keywords.

For search only, return a short list of IDs, names, durations, formats and sources. For execution, select the closest match given the requested action, performer, timing and skeleton. Use the chosen ID for reproducibility. Ask for clarification only if the remaining ambiguity materially affects the result. EMOSIC is upper-body only. Long recordings may need trimming. Paired RMC sessions require `--pair` on both search and execution to fetch both synchronized actors.

## Take the requested action

- Download only with `python3 scripts/motion.py fetch A-599b93708b --dir ./motions`. The result includes absolute clip paths and a checksum-verified .motion.json manifest with source and license.
- For a new Blender scene run `python3 scripts/motion.py import A-599b93708b --dir ./motions --out ./pickup.blend`. Import fetches automatically. No separate download step is needed. Use a fresh output name. A paired example is `python3 scripts/motion.py import HH01_001 --pair --out ./handoff.blend`.
- To add rigs to a saved project, supply `--project ./scene.blend --out ./scene-with-motion.blend`. This reads the saved project, preserves it, and creates a separate copy with its existing FPS and timeline. Report the imported action's playback range if it extends beyond that timeline. Unsaved edits in an open window are not included.
- To modify a currently open scene only when requested, use an available, authorized Blender Python bridge on that machine. Confirm the target file and Object Mode, then run fetch and pass the absolute local paths to the bridge as shown below. Use the helper as a module. Never run the batch entrypoint inside a live UI. Keep the live project unsaved unless the user asks to save. If no bridge is available, use a new .blend and explain the difference.

```python
import runpy
helper = runpy.run_path("/absolute/path/to/scripts/blender_import.py")
print(helper["import_manifest"]("/absolute/path/to/motions/A-599b93708b.motion.json"))
```

Use `--blender` with the executable path or set `BLENDER_PATH` if Blender isn't detected. If unavailable, still provide the downloaded clips, manifest and exact import command. For agents without local execution, give a relevant link to the [catalog](https://github.com/runningg0301-prog/open-motion-hub) or [packages](https://github.com/runningg0301-prog/open-motion-hub/blob/main/docs/downloads.md) and explain which step requires a local agent.

## Report what happened

Check the exit status and JSON. For batch imports require `reopened` and `motion_detected` for each dynamic clip. For live imports check the new action bindings and sample different frames, restoring the original frame. Do not claim success after a failed download or verification. A checksum mismatch must stop import. Provide output path, clip IDs, duration, source, license and any limitations. Keep the manifest for attribution.

Imports create independent rigs. BVH can be skeleton-only. Retargeting onto an existing character, adding props, and rendering are separate tasks. The public catalog excludes private Mixamo assets.
