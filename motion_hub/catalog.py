"""Motion-centric SQLite catalog. All paths are project relative."""
import gzip,collections,csv,base64,hashlib,io,json,math,os,re,sqlite3,struct,subprocess,tempfile,zipfile
from pathlib import Path
from contextlib import closing
from .glb import pack
ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'index.sqlite'
REPO='una-dinosauria/cmu-mocap'
TAGS=[
 ('对话表演','交谈 说话 对话','talk|speak|convers|discuss'),('对话表演','握手','shake hands|handshake'),('对话表演','挥手 打招呼','wav(e|ing)|greet'),('对话表演','拥抱','hug|embrac'),('对话表演','情绪 表演','emotion|angry|sad|happy|drunk|tired|scared|afraid|acting'),
 ('日常交互','弯腰','bend|lean over'),('日常交互','拾取 捡东西 拿起','pick.?up|scoop|grasp'),('日常交互','搬运 提东西','carr(y|ies|ying)|suitcase|lift'),('日常交互','推拉','push|pull'),('日常交互','清洁 打扫','clean|wash|sweep|mop'),('日常交互','投掷','throw|toss'),('日常交互','喝水','drink'),('日常交互','吃饭','eat(ing)?\\b'),('日常交互','打电话','phone'),('日常交互','伸手','reach'),
 ('坐卧起身','坐下 椅子','sit|chair|seated'),('坐卧起身','起身 站起','get(ting)? up|stand(ing)? up|rise'),('坐卧起身','躺卧','lie down|lying|lay down'),('受击倒地','跌倒 摔倒','fall|trip\\b|stumble|collapse'),('受击倒地','受伤','wound|injur|limp'),
 ('近战格挡','拳击 出拳 格斗','box(ing|er)|punch|jab'),('近战格挡','踢腿','kick'),('近战格挡','武术 格斗','martial|karate|fight|sword|kung|tai chi|wrestl|combat'),('远程射击','射击','gun|rifle|pistol'),
 ('舞蹈杂技','舞蹈 跳舞','danc|ballet|salsa|tango|waltz|choreog|lindy|samba'),('舞蹈杂技','杂技 空翻','flip|cartwheel|acrobat|gymnast|handstand'),
 ('运动训练','篮球','basketball|dribbl'),('运动训练','足球','soccer|football'),('运动训练','高尔夫','golf'),('运动训练','棒球','baseball'),('运动训练','网球','tennis'),('运动训练','滑板','skate'),('运动训练','运动 锻炼','sport|stretch|exercise|workout|yoga|weight|ball\\b'),
 ('游泳攀爬','攀爬','climb|ladder'),('游泳攀爬','游泳','swim|breaststroke'),('跳跃闪避','跳跃 跳起','jump|hop|leap|skip'),('跳跃闪避','翻滚','roll'),('跳跃闪避','闪避','dodge|duck'),
 ('行走跑动','上下楼梯 台阶','stairs?|steps?|staircase'),('行走跑动','跑步 奔跑','run|jog|sprint'),('行走跑动','行走 走路 步行','walk|stroll|march|stride'),('行走跑动','蹲下','squat|crouch|kneel'),('行走跑动','爬行','crawl'),('行走跑动','转身 转向','turn|pivot|spin'),('站立待机','站立','stand|idle')]
TAGS = [
 ('对话表演','大笑 笑声 开心','laugh|chuckle'),('对话表演','哭泣 伤心','cry|sob|weep'),('对话表演','讲故事 说话 叙述','story'),('对话表演','儿歌 表演','nursery rhyme'),('对话表演','手势 比划','gestur|hand signal'),('对话表演','观察 张望 环顾','look|glance'),('对话表演','点头','nod'),('对话表演','鞠躬','bowing'),
 ('双人互动','安慰 双人','comfort'),('双人互动','保护 双人','shelter|protect'),('双人互动','双人 互动','2 subjects|two.person|partner'),
 ('模仿表演','动物模仿','human subject|chicken|elephant|monkey|cat\\b|dog\\b|bear\\b|snake|penguin|mouse|prairie dog'),
 ('行走跑动','潜行 偷偷走','sneak|tiptoe'),('行走跑动','侧移 横移','sidestep|side step'),('行走跑动','跨越 障碍','obstacle|overstep'),('行走跑动','平衡','balance'),
 ('日常交互','摩托车 骑行','motorcycle'),('日常交互','咖啡 杯子','coffee|mug'),('日常交互','开门','open.*door'),('日常交互','关门','clos.*door'),('日常交互','开合','opening|closing'),('日常交互','放下 摆放','set down|put down|placing|place '),('日常交互','等待','wait'),('日常交互','工具 修理','bolt|hammer|wrench|sawing|screw'),('日常交互','穿衣','dress|shirt|jacket'),('日常交互','清扫','broom|vacuum'),('日常交互','写字','writing|write'),('日常交互','读书','reading|book'),
 ('运动训练','关节活动 热身','range of motion|rom\\b'),('运动训练','挥杆','swing|putt|tee '),('舞蹈杂技','查尔斯顿舞 舞蹈','charleston|charelston'),('游泳攀爬','游泳 蛙泳','breast stroke'),('游泳攀爬','游泳','backstroke|butterfly|freestyle|side stroke'),
]+TAGS
EXTRA={'forward':'向前 前进','backward':'向后 后退 倒退','left':'向左 左侧','right':'向右 右侧','slow':'慢速 慢走','fast|brisk':'快速 快走','sad':'悲伤 难过','happy':'开心 高兴','angry':'生气 愤怒','drunk':'醉酒 喝醉','tired':'疲惫 累','afraid|scared':'害怕 恐惧','box\\b':'箱子','suitcase':'行李箱','table':'桌子','floor|ground':'地面','monkey':'猴子','dog':'狗','cat\\b':'猫','chicken':'鸡','elephant':'大象','bear':'熊','snake':'蛇','mouse':'老鼠'}
def cmu(i):
 title=re.sub(r'(?<=[a-z])(?=[A-Z])',' ',i['en'])
 hits=[(cat,t) for cat,t,p in TAGS if re.search(r'\b(?:'+p+')',title,re.I)]
 extra=' '.join(v for p,v in EXTRA.items() if re.search(r'\b(?:'+p+')',title,re.I))
 if not hits and title and title.lower()!='unknown':
  topics={'golf':'高尔夫','Basketball':'篮球','Swimming':'游泳','Swimming 2':'游泳','punching female':'拳击','indian dance':'印度舞','Skateboard Motions':'滑板','Carry Suitcase with Varying Weights':'携带行李箱','Charleston Dance':'查尔斯顿舞','Charelston Dancing':'查尔斯顿舞'}
  if i['subject'] in topics:hits=[('按组标注',topics[i['subject']]+'（组）')]
 uid=i['id']
 return dict(**i,cn=' · '.join(t.split()[0] for _,t in hits[:3]) or ('未标注' if not title or title.lower()=='unknown' else '其他动捕'),
  keywords=extra+' '+' '.join(t for _,t in hits),category=hits[0][0] if hits else '其他动捕',rig='CMU 真人动捕',key='CMU',format='bvh',pose=False,
  file=f'Clips/CMU/{uid}.bvh',licence='CMU / cgspeed',url=f'https://github.com/{REPO}/blob/{i["rev"]}/{i["path"]}',
  raw=f'https://raw.githubusercontent.com/{REPO}/{i["rev"]}/{i["path"]}',asset=uid)
def bvh_info(data):
 head,body=data.split(b'MOTION',1)
 if not head.strip().startswith(b'HIERARCHY') or b'ROOT' not in head:raise ValueError('Invalid BVH hierarchy')
 lines=body.strip().splitlines(); count=int(lines[0].split(b':')[1]);step=float(lines[1].split(b':')[1])
 cols=sum(map(int,re.findall(rb'CHANNELS\s+(\d+)',head)))
 if not cols or count<1 or not step>0 or not math.isfinite(step) or count!=len(lines)-2:raise ValueError('Invalid BVH header or frame count')
 for line in lines[2:]:
  nums=line.split()
  if len(nums)!=cols or not all(map(math.isfinite,map(float,nums))):raise ValueError('Invalid BVH frame')
 return dict(frames=count,fps=round(1/step,4),seconds=round((count-1)*step,4),bones=len(re.findall(rb'\b(?:ROOT|JOINT)\s+',head)),sha256=hashlib.sha256(data).hexdigest())
def checked(item,b):
 if item.get('blob'):
  actual=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest()
  if actual!=item['blob']:raise ValueError('BVH does not match pinned Git blob')
 if item.get('sha256') and hashlib.sha256(b).hexdigest()!=item['sha256']:raise ValueError('SHA256 failed')
def write(p,data):
 p.parent.mkdir(exist_ok=True,parents=True)
 with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as t:t.write(data)
 os.replace(t.name,p)
def dumps(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def entries():
 for i in json.loads((ROOT/'Data/catalog.json').read_text()):
  yield dict(i,format='glb',fps=30)
 groups=collections.defaultdict(list)
 for line in (ROOT/'catalogs/cmu.jsonl').read_text().splitlines():
  data=json.loads(line);groups[data['blob']].append(data)
 meta=ROOT/'catalogs/cmu-meta.json'
 canonical=set(json.loads(meta.read_text())) if meta.exists() else set()
 for members in groups.values():
  members.sort(key=lambda x:(x['id'] not in canonical,not (ROOT/'Clips/CMU'/(x['id']+'.bvh')).exists(),x['en'].lower() in ('','unknown')))
  a=cmu(members[0])
  if len(members)>1:
   a['aliases']=[x['id'] for x in members[1:]]
   for x in members[1:]:a['keywords']+=' '+x['id']+' '+x['en']+' '+cmu(x)['keywords']
  yield a
 for key in ('ACCAD','MPI','BCU','STYLE'):
  source=ROOT/'catalogs'/(key+'.jsonl')
  if source.exists():
   for line in source.read_text().splitlines():
    a=json.loads(line)
    a['attribution']={'BCU':'Mathew Randall, Carlo Harvey, Ian Williams. Correlation as a measure for alignment and similarity of human motions. Computer Animation and Virtual Worlds, e2157. ODC-By.','ACCAD':'Open Motion Project by ACCAD / The Ohio State University. CC BY 3.0.','STYLE':'The 100STYLE Dataset - Ian Mason. CC BY 4.0.','MPI':'Ekaterina Volkova. MPI EMBM Database Mocap Files and Descriptive Metadata, Figshare, 2014. CC BY 4.0.'}[key]
    yield a
 for source in sorted((ROOT/'catalogs').glob('round3-*.jsonl')):
  for line in source.read_text().splitlines():yield json.loads(line)
 for f in sorted((ROOT/'catalogs/local').glob('*.json')):yield json.loads(f.read_text())
 from .mixamo import enriched
 yield from enriched(ROOT/'Private/Mixamo')
def build():
 from .packs import index
 packs=index(ROOT)
 meta=ROOT/'catalogs/cmu-meta.json'
 cmu_info=json.loads(meta.read_text()) if meta.exists() else {}
 rows=[];verified={}
 for manifest in sorted((ROOT/'catalogs').glob('cached-*.json')):
  verified.update(json.loads(manifest.read_text()))
 for a in entries():
  if a.get('round')!=3:a['keywords']=a.get('keywords','').replace('本轮新增','上批新增')
  if a['id'] in cmu_info:a.update(cmu_info[a['id']])
  if a['id'] in packs:
   a['package'],a['package_size'],a['zip_offset'],a['zip_size']=packs[a['id']]
   thumb='Data/thumbs/'+a['id']+'.webp'
   if (ROOT/thumb).is_file():a['thumb']=thumb
  p=ROOT/a['file'];a['cached']=p.is_file()
  if a['cached']:
   data=p.read_bytes();checked(a,data)
   if a['format']=='bvh':
    js=ROOT/'Data/BVH'/(a['id']+'.js')
    prev=verified.get(a['id'],{})
    if prev.get('sha256')==hashlib.sha256(data).hexdigest() and js.is_file() and hashlib.sha256(js.read_bytes()).hexdigest()==prev.get('js_sha256'):
     a.update(prev)
    else:
     a.update(bvh_info(data))
     payload=b'window.bvhData="'+base64.b64encode(gzip.compress(data,compresslevel=2,mtime=0))+b'"'
     write(js,payload)
     verified[a['id']]={k:a[k] for k in ('frames','seconds','fps','bones','sha256')}
     verified[a['id']]['js_sha256']=hashlib.sha256(payload).hexdigest()
    a['compressed']=True
    thumb='Data/thumbs/'+a['id']+'.webp'
    if (ROOT/thumb).is_file():a['thumb']=thumb
    if a['key']=='CMU' and a['seconds']<.25:
     a['keywords']+=' 极短 待核对'
     a['cn']='极短 · '+a['cn']
  rows.append(a)
 if verified:write(ROOT/'catalogs/cached-all.json',dumps(verified).encode())
 with closing(sqlite3.connect(DB)) as c, c:
  c.execute('BEGIN IMMEDIATE')
  c.execute('DROP TABLE IF EXISTS motions')
  c.execute('CREATE TABLE motions(id TEXT PRIMARY KEY, source TEXT, fmt TEXT, category TEXT, pose INTEGER, cached INTEGER, seconds REAL, tokens TEXT, payload TEXT)')
  for a in rows:
   text=' '.join(str(a.get(k,'')) for k in ('id','key','rig','cn','en','keywords','category','format','licence')).lower()
   c.execute('INSERT INTO motions VALUES (?,?,?,?,?,?,?,?,?)',(a['id'],a['key'],a['format'],a['category'],int(a['pose']),a['cached'],a.get('seconds'),text,dumps(a)))
  c.execute('DROP TABLE IF EXISTS aliases')
  c.execute('CREATE TABLE aliases(alias TEXT PRIMARY KEY COLLATE NOCASE, target TEXT NOT NULL)')
  c.executemany('INSERT INTO aliases VALUES (?,?)',[(alias,a['id']) for a in rows for alias in a.get('aliases',[])])
  c.execute('CREATE INDEX by_source ON motions(source,category)')
  c.execute('CREATE INDEX by_type ON motions(fmt,cached)')
 write(ROOT/'Data/catalog.js',('window.rows='+dumps(rows)).encode())
 csvfile=io.StringIO()
 w=csv.writer(csvfile)
 w.writerow('编号 中文标签 原文 分类 来源 骨架 格式 本地缓存 静态姿势 原始帧数 帧率 秒数 关节数 相对路径 来源链接 许可 检索词'.split())
 for entry in rows:
  w.writerow([entry.get(k,'') for k in 'id cn en category key rig format cached pose frames fps seconds bones file url licence keywords'.split()])
 write(ROOT/'动作索引.csv',csvfile.getvalue().encode('utf-8-sig'))
 return stats()
def connect():
 if not DB.exists():build()
 return sqlite3.connect(DB)
def stats():
 with closing(connect()) as c:
  n,p,l=c.execute('SELECT count(*),sum(pose),sum(cached) FROM motions').fetchone()
  return dict(indexed=n,poses=p,cached=l,remote=n-l,sources=dict(c.execute('SELECT source,count(*) FROM motions GROUP BY source')))
def get(id):
 with closing(connect()) as c:row=c.execute('SELECT payload FROM motions WHERE id=? COLLATE NOCASE',(id,)).fetchone()
 if not row:
  with closing(connect()) as c:row=c.execute('SELECT payload FROM motions JOIN aliases ON target=motions.id WHERE alias=?',(id,)).fetchone()
 if not row:raise KeyError(id)
 return json.loads(row[0])
def search(query='',source=None,format=None,category=None,cached=False,limit=20,offset=0,poses=False,min_seconds=None,max_seconds=None):
 rules=[];args=[];literal=query.strip().lower()
 query=re.sub('捡起东西|捡东西|捡起|拿东西',' 拾取 ',query)
 query=re.sub('弯腰|起身|走路|坐下|跑步|说话|跳跃|挥手|转身|向前|向后',lambda m:' '+m[0]+' ',query)
 for term in query.lower().split():rules.append('instr(tokens,?)>0');args.append(term)
 for col,val in [('source',source),('fmt',format),('category',category)]:
  if val:rules.append(col+'=? COLLATE NOCASE');args.append(val)
 if cached:rules.append('cached=1')
 if not poses:rules.append('pose=0')
 for op,x in [('>=',min_seconds),('<=',max_seconds)]:
  if x is not None:rules.append('seconds'+op+'?');args.append(float(x))
 sql='SELECT payload FROM motions WHERE '+(' AND '.join(rules) or '1')+""" ORDER BY CASE WHEN lower(id)=? THEN 0 WHEN lower(json_extract(payload,'$.cn'))=? THEN 1 WHEN lower(json_extract(payload,'$.en'))=? THEN 2 WHEN instr(lower(json_extract(payload,'$.cn')),?)>0 THEN 3 ELSE 4 END,cached DESC,rowid LIMIT ? OFFSET ?"""
 args.extend([literal]*4)
 with closing(connect()) as c:
  return [{k:v for k,v in json.loads(row[0]).items() if k in ('id','cn','en','key','category','rig','seconds','format','cached','licence','pose','package')} for row in c.execute(sql,args+[max(1,min(500,int(limit))),max(0,int(offset))])]
def download(url):
 if not url.startswith(('https://raw.githubusercontent.com/','https://opengameart.org/')):raise ValueError('Unknown source')
 return subprocess.run(['curl','--proto','=https','-fsSL','--retry','2','--max-time','120','--max-filesize','104857600',url],check=True,stdout=subprocess.PIPE).stdout
def seed(a):
 src=json.loads((ROOT/'Sources/sources.json').read_text())[a['key']]
 path=ROOT/'Sources'/(a['key']+'.glb')
 raw=path.read_bytes() if path.exists() else download(src['file'])
 if raw[:2]==b'PK':
  with zipfile.ZipFile(io.BytesIO(raw)) as z:raw=z.read(next(i for i in z.namelist() if i.endswith(('Standard.glb','KayKit_AnimatedCharacter_v1.2.glb'))))
 checked(src,raw)
 if not path.exists():write(path,raw)
 n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n])
 return pack(g,raw[28+n:],[next(x for x in g['animations'] if x['name']==a['en'])])
def fetch(id,refresh=True):
 a=get(id);path=ROOT/a['file']
 if path.exists():b=path.read_bytes()
 elif a['key']=='CMU':b=download(a['raw'])
 elif a.get('package'):
  from .packs import single
  b=single(ROOT,a)
 elif a['format']!='glb':raise FileNotFoundError(path)
 else:b=seed(a)
 checked(a,b)
 if a['format']=='bvh':a.update(bvh_info(b))
 if not path.exists():write(path,b)
 credit=ROOT/'Credits'/(a['id']+'.json')
 write(credit,dumps({k:a.get(k) for k in ('id','asset','licence','url','sha256','file','attribution','key')}).encode())
 if refresh and not a['cached']:build()
 return dict(id=a['id'],path=str(path),sha256=a['sha256'],credit=str(credit),seconds=a['seconds'])
def add(path,title,category='本地动作',licence='未核实'):
 data=Path(path).read_bytes();meta=bvh_info(data);uid='LOCAL-'+meta['sha256'][:16]
 a=dict(**meta,id=uid,cn=title,en=Path(path).stem,key='LOCAL',category=category,licence=licence,format='bvh',pose=meta['frames']==1,rig='本地骨架',keywords='',asset=uid,url='',file='Clips/LOCAL/'+uid+'.bvh')
 write(ROOT/a['file'],data);write(ROOT/'catalogs/local'/(uid+'.json'),dumps(a).encode());build();return get(uid)
