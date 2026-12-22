"""Download and verify official release archives. Only indexed clip paths are installed."""
import hashlib,json,re,subprocess,tempfile,zipfile,sys
from pathlib import Path
BASE='https://github.com/runningg0301-prog/open-motion-hub/releases/download/v1.0.0/'

def manifest(root):
    f=root/'catalogs/packs.json'
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}

def index(root):
    return {uid:(name,meta['size'],offset,n) for name,meta in manifest(root).items()
            for uid,(offset,n) in meta['members'].items()}

def sha(file):
    h=hashlib.sha256()
    with file.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def archive(root,name,meta,folder=None):
    if not re.fullmatch(r'[A-Z]+-[0-9]{2}\.zip',name):raise ValueError(name)
    dest=Path(folder) if folder else root/'Downloads'
    path=dest/name
    if not path.exists():
        if folder:raise FileNotFoundError(path)
        dest.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest,delete=False,suffix='.part') as f:tmp=Path(f.name)
        try:
            subprocess.run(['curl','-fsSL','--proto','=https','--retry','3','--connect-timeout','25',
                            '--max-time','1200','--max-filesize',str(meta['size']),BASE+name,'-o',str(tmp)],check=True)
            if tmp.stat().st_size!=meta['size'] or sha(tmp)!=meta['sha256']:raise ValueError('下载校验失败 '+name)
            tmp.replace(path)
        finally:tmp.unlink(missing_ok=True)
    elif path.stat().st_size!=meta['size'] or sha(path)!=meta['sha256']:
        raise ValueError('压缩包校验失败，请重新下载 '+name)
    return path

def read_clip(z,a):
    from .catalog import checked
    if not re.fullmatch(r'Clips/[A-Z]+/[A-Za-z0-9_-]+\.(bvh|fbx)',a['file']):raise ValueError(a['file'])
    if z.getinfo(a['file']).file_size>512*1024**2:raise ValueError('File too large')
    data=z.read(a['file'])
    checked(a,data)
    return data

def single(root,a):
    name=a['package']
    meta=manifest(root)[name]
    if a['id'] not in meta['members']:raise ValueError(a['id'])
    with zipfile.ZipFile(archive(root,name,meta)) as z:return read_clip(z,a)

def install(sources,folder=None):
    from . import catalog as c
    wanted={x.upper().removesuffix('.ZIP') for x in sources}
    packs=manifest(c.ROOT)
    known={'ALL'}|{n.split('-')[0] for n in packs}|{n[:-4] for n in packs}
    if wanted-known:raise ValueError('未知来源 '+', '.join(sorted(wanted-known)))
    rows={a['id']:a for a in c.entries() if a['key'] in known}
    count=skipped=0
    for name,meta in packs.items():
        if not wanted & {'ALL',name.split('-')[0],name[:-4]}:continue
        pending=[]
        for uid in meta['members']:
            a=rows[uid]
            p=c.ROOT/a['file']
            if p.exists():
                if sha(p)!=a['sha256']:raise ValueError('本地文件校验失败，已保留原件 '+str(p))
                skipped+=1
            else:pending.append(a)
        if not pending:continue
        print(name,len(pending),file=sys.stderr,flush=True)
        with zipfile.ZipFile(archive(c.ROOT,name,meta,folder)) as z:
            for a in pending:
                c.write(c.ROOT/a['file'],read_clip(z,a));count+=1
    return dict(installed=count,verified_existing=skipped,library=c.build())
