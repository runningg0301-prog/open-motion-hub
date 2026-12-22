"""Blender > Scripting > Open this file > Run Script. Session only."""
import bpy,sys
from pathlib import Path
ROOT=Path(bpy.path.abspath(__file__)).resolve().parents[1]
if not (ROOT/'motion_hub/catalog.py').is_file():
    raise RuntimeError('请从动作库的 Blender 文件夹直接打开此脚本')
sys.path.insert(0,str(ROOT))
try:
    from motion_hub import catalog
finally:
    sys.path.pop(0)

class MOTIONHUB_OT_import(bpy.types.Operator):
    bl_idname='motionhub.load'
    bl_label='导入独立动作'
    bl_description='导入到当前场景，保留原有角色，在线条目会先下载并校验'
    bl_options={'REGISTER','UNDO'}
    uid:bpy.props.StringProperty()
    def execute(self,context):
        try:
            info=catalog.get(self.uid)
            path=catalog.fetch(self.uid)['path']
            before=set(bpy.data.objects)
            if info['format']=='fbx':
                bpy.ops.import_scene.fbx(filepath=path,use_image_search=False,use_anim=True)
            elif info['format']=='glb':
                bpy.ops.import_scene.gltf(filepath=path,bone_heuristic='BLENDER')
            else:
                bpy.ops.import_anim.bvh(filepath=path,axis_forward="Y" if info.get("axis")=="Z" else "-Z",axis_up=info.get("axis","Y"),frame_start=1,use_fps_scale=True,update_scene_fps=False,global_scale=.056 if info['key']=='CMU' else info.get('scale',1.0))
            arm=next(o for o in context.scene.objects if o not in before and o.type=='ARMATURE')
            arm.name=self.uid+' '+info['cn']
            if arm.animation_data and arm.animation_data.action:
                arm.animation_data.action.name=arm.name
            context.view_layer.objects.active=arm
            self.report({'INFO'},'已导入 '+arm.name)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class MOTIONHUB_PT_library(bpy.types.Panel):
    bl_label='三维人物动作库'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='人物动作'
    def draw(self,context):
        ui=self.layout
        wm=context.window_manager
        ui.prop(wm,'motionhub_query',text='',icon='VIEWZOOM')
        ui.prop(wm,'motionhub_cached',text='仅本地')
        ui.prop(wm,'motionhub_pose',text='包含静态姿势')
        ui.label(text='导入新骨架 · 前 15 条匹配')
        items=catalog.search(wm.motionhub_query,cached=wm.motionhub_cached,poses=wm.motionhub_pose,limit=15)
        if not items:ui.label(text='没有匹配的动作')
        for item in items:
            ui.operator('motionhub.load',text=item['id']+'  '+item['cn'],icon='IMPORT' if item['cached'] else 'URL').uid=item['id']

def register():
    wm=bpy.types.WindowManager
    for c in (MOTIONHUB_OT_import,MOTIONHUB_PT_library):
        old=getattr(bpy.types,c.__name__,None)
        if old:bpy.utils.unregister_class(old)
        bpy.utils.register_class(c)
    wm.motionhub_query=bpy.props.StringProperty(name='动作名或编号',options={'TEXTEDIT_UPDATE'})
    wm.motionhub_cached=bpy.props.BoolProperty(default=True)
    wm.motionhub_pose=bpy.props.BoolProperty(default=False)
if __name__=='__main__':register()
