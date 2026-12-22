import bpy,math,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
rows=json.loads((root/'Data/catalog.json').read_text())
for code in 'QRP':
 bpy.ops.wm.open_mainfile(filepath=str(root/'Blender'/(code+'.blend')),load_ui=False,use_scripts=False)
 sc=bpy.context.scene;rig=next(o for o in sc.objects if o.type=='ARMATURE')
 assert len(bpy.data.actions)==len([a for a in rows if a['id'][0]==code])
 for a in bpy.data.actions:
  x=next(x for x in rows if x['id']==a['motion_id'])
  assert a.asset_data and a.preview and a.preview.image_size[0]>0,a.name
  assert abs(a.frame_range[1]+1-x['frames'])<.01
  rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0]
  def state(t):
   sc.frame_set(t);return [v for b in rig.pose.bones for row in b.matrix for v in row]
  m0=state(0)
  diff=max(max(abs(i-j) for i,j in zip(m0,state(round(f*a.frame_range[1])))) for f in (.2,.45,.67,.9,1))
  assert (diff>1e-5)!=x['pose'],(a.name,diff)
 print('VERIFIED',code,len(bpy.data.actions),flush=True)
for p in sorted((root/'Clips/CMU').glob('*.bvh')):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_anim.bvh(filepath=str(p),update_scene_fps=True,global_scale=.01)
 a=bpy.context.object.animation_data.action
 assert a.frame_range[1]>1
 print('VERIFIED',p.name,a.frame_range[:])
