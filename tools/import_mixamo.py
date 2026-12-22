"""Import locally downloaded Mixamo animation FBX files. No network requests."""
import bpy,sys,re,hashlib,json,tempfile,zipfile,base64,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from motion_hub import catalog as c

def candidates(source):
    files=[source] if source.is_file() else sorted(p for p in source.rglob('*') if p.is_file())
    for p in files:
        if p.name.startswith('.') or p.is_symlink():continue
        if p.suffix.lower()=='.fbx':
            yield p.stem,p.read_bytes()
        elif p.suffix.lower()=='.zip':
            with zipfile.ZipFile(p) as z:
                for item in z.infolist():
                    f=Path(item.filename)
                    if f.suffix.lower()=='.fbx' and not f.name.startswith('.') and '__MACOSX' not in f.parts:
                        if item.file_size>256*1024*1024:raise ValueError('FBX 超过 256 MB，请单独解压')
                        yield f.stem,z.read(item)

def convert(name,data,tmp,pack):
    sha=hashlib.sha256(data).hexdigest()
    uid='MX-'+sha[:16]
    dest=ROOT/'Private/Mixamo'
    manifest=dest/(uid+'.json')
    original=dest/(uid+'.fbx')
    preview=dest/(uid+'.js')
    if manifest.is_file() and original.is_file() and preview.is_file():
        c.checked(json.loads(manifest.read_text()),original.read_bytes())
        return '重复',uid
    if not data.startswith(b'Kaydara FBX Binary'):raise ValueError('请选择 FBX Binary')
    filepath=tmp/'motion.fbx';filepath.write_bytes(data)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.render.fps=30;sc.render.fps_base=1
    bpy.ops.import_scene.fbx(filepath=str(filepath),use_anim=True,use_image_search=False,ignore_leaf_bones=False)
    arms=[o for o in sc.objects if o.type=='ARMATURE' and o.animation_data and o.animation_data.action]
    if len(arms)!=1:raise ValueError('需要一个带动作的骨架')
    ob=arms[0];action=ob.animation_data.action
    if not any(re.search(r'mixamorig\d*[:_]Hips$',b.name,re.I) for b in ob.data.bones):
        raise ValueError('未识别 Mixamo Hips 骨骼，已跳过')
    if len([a for a in bpy.data.actions if a.name.startswith(ob.name+'|')])>1:
        raise ValueError('包含多个 Take，请先拆成单动作文件')
    start,end=map(round,action.frame_range)
    if end<start or end-start>36000:raise ValueError('帧范围异常')
    bpy.context.view_layer.objects.active=ob
    # Sample evaluated joint heads in world coordinates, including FBX axis/scale transforms.
    bones=list(ob.pose.bones)
    lookup={b.name:i for i,b in enumerate(bones)}
    parent=[lookup[b.parent.name] if b.parent else -1 for b in bones]
    if parent.count(-1)!=1 or parent[0]!=-1:raise ValueError('需要单一根骨骼')
    names=[b.name for b in bones]
    frames=[]
    for t in range(start,end+1):
        sc.frame_set(t)
        xyz=[]
        for b in bones:
            v=ob.matrix_world @ b.head
            xyz.extend([round(v.x,5),round(v.z,5),round(-v.y,5)])
        frames.append(xyz)
    raw=json.dumps(dict(names=names,parent=parent,frames=frames),allow_nan=False,separators=(',',':')).encode()
    meta=dict(frames=len(frames),fps=30,bones=len(bones),seconds=round((end-start)/30,4),preview_sha256=hashlib.sha256(raw).hexdigest())
    pose=all(x==frames[0] for x in frames)
    title=re.sub(r'[_-]+',' ',name).strip()
    label=c.cmu(dict(id=uid,en=title,subject='',rev='',path=''))
    cn=label['cn'] if label['cn'] not in ('其他动捕','未标注') else title
    entry=dict(**meta,pack=pack,id=uid,key='Mixamo',format='fbx',asset=uid,en=name,cn=cn,category='静态姿势' if pose else label['category'],
               keywords='Mixamo '+label['keywords'],rig='Mixamo',pose=pose,sha256=sha,licence='Adobe Mixamo · 项目内使用',
               file=original.relative_to(ROOT).as_posix(),url='https://www.mixamo.com/',preview=preview.relative_to(ROOT).as_posix())
    c.write(original,data)
    c.write(preview,b'window.bvhData="'+base64.b64encode(raw)+b'"')
    c.write(manifest,c.dumps(entry).encode())
    return '新增',uid

def main():
    paths=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    result=[]
    with tempfile.TemporaryDirectory() as t:
        for src in paths or [ROOT/'Mixamo待导入']:
            src=Path(src).resolve()
            if not src.exists():raise FileNotFoundError(src)
            try:
                for name,data in candidates(src):
                    try:
                        status,uid=convert(name,data,Path(t),src.stem if src.suffix.lower()=='.zip' else 'Individual')
                    except Exception as e:status,uid='失败',str(e);traceback.print_exc()
                    result.append((status,name,uid));print('MIXAMO',*result[-1],flush=True)
            except Exception as e:result.append(('失败',src.name,str(e)))
    if any(x[0]!='失败' for x in result):print(c.build())
    if result:c.write(ROOT/'Private/导入结果.json',json.dumps(result,ensure_ascii=False,indent=2).encode())
    print('新增、重复、失败',*[sum(i[0]==k for i in result) for k in ('新增','重复','失败')],flush=True)
    if any(i[0]=='失败' for i in result):raise RuntimeError('有文件未入库，详见 Private/导入结果.json')
if __name__=='__main__':main()
