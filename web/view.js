import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
const $=id=>document.getElementById(id)
const stage=$('stage'),r=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})
stage.prepend(r.domElement);r.setPixelRatio(Math.min(2,devicePixelRatio))
const sc=new T.Scene(),cam=new T.PerspectiveCamera(31,1,.01,100),orbit=new OrbitControls(cam,r.domElement)
orbit.minDistance=.6;orbit.maxDistance=15;orbit.maxPolarAngle=Math.PI*.91
const sky=new T.HemisphereLight(0xf7faff,0xc3b6ae,1.7);sc.add(sky)
function light(col,p,x,y,z){const l=new T.DirectionalLight(col,p);l.position.set(x,y,z);sc.add(l)}
light(0xfff7eb,2.15,4,6,3);light(0xafdfff,2,-3,3,-4)
const grid=new T.GridHelper(20,80,0x48606b,0x344755)
grid.material.transparent=true;grid.material.opacity=.48;sc.add(grid)
const cv=document.createElement('canvas');cv.width=cv.height=128;const ctx=cv.getContext('2d')
const gr=ctx.createRadialGradient(64,64,2,64,64,62);gr.addColorStop(0,'#010611a0');gr.addColorStop(1,'#00000000')
ctx.fillStyle=gr;ctx.fillRect(0,0,128,128)
const shadow=new T.Mesh(new T.PlaneGeometry(1.7,1.3),new T.MeshBasicMaterial({map:new T.CanvasTexture(cv),transparent:true,depthWrite:false}))
shadow.rotation.x=-Math.PI/2;shadow.position.y=.004;sc.add(shadow)
let mixer,action,obj,clip,bones,now,playing=true,clock=performance.now(),active='',version=0,focus=new T.Vector3(0,.91,0),radius=4.4
function resize(){const w=stage.clientWidth,h=stage.clientHeight;cam.aspect=w/h;cam.updateProjectionMatrix();r.setSize(w,h)}
new ResizeObserver(resize).observe(stage);resize()
function reset(angle=.55){orbit.target.copy(focus);cam.position.copy(focus).add(new T.Vector3(Math.sin(angle),.195,Math.cos(angle)).multiplyScalar(radius*Math.max(1,.81/cam.aspect)));orbit.update()}
const cache={}
async function model(code){
 if(!cache[code])cache[code]=new Promise((yes,no)=>{
 const s=document.createElement('script');s.src='Data/'+code+'.js';s.onerror=no;s.onload=()=>{
 const b=Uint8Array.from(atob(window.payload),c=>c.charCodeAt(0));window.payload=null
 new GLTFLoader().parse(b.buffer,'',yes,no)};document.head.appendChild(s)})
 return cache[code]
}
const btn=$('play'),time=$('time'),range=$('timeline')
function pause(p){playing=!p&&!now.pose;btn.textContent=playing?'Ⅱ':'▶';btn.title=playing?'暂停（空格）':'播放（空格）'}
import {BVHLoader} from 'three/examples/jsm/loaders/BVHLoader.js'
let updateBody=null,rate=30,blobURL=null
const sphere=new T.SphereGeometry(1,12,10),cyl=new T.CylinderGeometry(.78,1,1,12),gold=new T.MeshStandardMaterial({color:0xfad081}),teal=new T.MeshStandardMaterial({color:0x54dcbc})
const loaded=new Map()
function fbxSkeleton(text,fps){
 const {names,parent,frames}=JSON.parse(text)
 const bones=names.map((n,i)=>{const bone=new T.Bone();bone.name='joint'+i;bone.userData.label=n;bone.userData.head=/[:_]head$/i.test(n);return bone})
 const times=frames.map((_,i)=>i/fps)
 const tracks=bones.map((b,i)=>{
  let pi=parent[i];if(pi>=0)bones[pi].add(b)
  const xyz=new Float32Array(frames.length*3)
  for(let j=0;j<frames.length;j++){
   for(let d=0;d<3;d++)xyz[j*3+d]=frames[j][3*i+d]-(pi<0?0:frames[j][3*pi+d])
  }
  return new T.VectorKeyframeTrack(b.name+'.position',times,xyz)
 })
 return {skeleton:{bones},clip:new T.AnimationClip('FBX',(frames.length-1)/fps,tracks)}
}
// BVHs with absolute local position channels, arbitrary rotation order and long takes.
// Use typed tracks and leave original bytes intact for the download link.
function readMotion(text,row){
 const cut=text.indexOf('MOTION'),header=text.slice(0,cut),stack=[],defs=[],bones=[]
 let col=0,def
 for(const line of header.split(/\r?\n/)){
  const w=line.trim().split(/\s+/)
  if(['ROOT','JOINT','End'].includes(w[0])){
   const bone=new T.Bone();bone.name='j'+defs.length;bone.userData.label=w.slice(1).join(' ').split(':').pop()
   const parent=stack.at(-1)
   if(parent)parent.add(bone)
   stack.push(bone);bones.push(bone)
   def={bone,channels:[]};defs.push(def)
  }else if(w[0]==='}')stack.pop()
  else if(w[0]==='OFFSET')def.bone.position.set(...w.slice(1).map(Number))
  else if(w[0]==='CHANNELS'){
   def.channels=w.slice(2);def.start=col;col+=Number(w[1])
  }
 }
 const lines=text.slice(cut+6).trim().split(/\r?\n/),n=Number(lines[0].split(':')[1]),dt=Number(lines[1].split(':')[1])
 if(n!==row.frames||n+2!==lines.length||col!==row.nchan)throw Error('BVH mismatch')
 if(row.gaps)for(const [start,end] of row.gaps){const held=lines[(start<=2&&end+1<n?end+1:Math.max(0,start-1))+2];for(let i=start;i<=end;i++)lines[i+2]=held}
 const times=new Float32Array(n),tracks=[],euler=new T.Euler(),q=new T.Quaternion()
 const active=defs.filter(d=>d.channels.length)
 for(const d of active){
  d.order=d.channels.filter(c=>c.endsWith('rotation')).map(c=>c[0]).join('')
  d.rot=['X','Y','Z'].map(x=>d.start+d.channels.indexOf(x+'rotation'))
  d.loc=['X','Y','Z'].map(x=>d.start+d.channels.indexOf(x+'position'))
  if(d.order.length===3)d.q=new Float32Array(n*4)
  if(d.channels.includes('Xposition'))d.p=new Float32Array(n*3)
 }
 const rad=Math.PI/180
 for(let i=0;i<n;i++){
  times[i]=i*dt;const data=lines[i+2].trim().split(/\s+/)
  for(const d of active){
   if(d.p){d.p[3*i]=+data[d.loc[0]];d.p[3*i+1]=+data[d.loc[1]];d.p[3*i+2]=+data[d.loc[2]]}
   if(d.q){
    euler.set(data[d.rot[0]]*rad,data[d.rot[1]]*rad,data[d.rot[2]]*rad,d.order)
    q.setFromEuler(euler).toArray(d.q,4*i)
   }
  }
 }
 for(const d of active){
  if(d.p)tracks.push(new T.VectorKeyframeTrack(d.bone.name+'.position',times,d.p))
  if(d.q)tracks.push(new T.QuaternionKeyframeTrack(d.bone.name+'.quaternion',times,d.q))
 }
 return {skeleton:{bones},clip:new T.AnimationClip('BVH',(n-1)*dt,tracks)}
}

const selectedPacks=new Map()
const packLink=row=>'https://github.com/runningg0301-prog/open-motion-hub/releases/download/v1.0.0/'+row.package
async function unpack(row,file){
 if(file.size!==row.package_size)throw Error('文件大小不符，请选择 '+row.package)
 const input=file.slice(row.zip_offset,row.zip_offset+row.zip_size).stream()
 const bytes=new Uint8Array(await new Response(input.pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer())
 const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('')
 if(sha!==row.sha256)throw Error('动作校验失败，请重新下载 '+row.package)
 return bytes
}
async function openBVH(row,v){
 const uid=row.id
 let bytes=loaded.get(uid)
 if(!bytes&&!row.cached&&row.package&&row.format==='bvh')bytes=await unpack(row,selectedPacks.get(row.package))
 if(!bytes&&(row.cached||row.key==='BCU')){
 bytes=await new Promise((ok,no)=>{let s=document.createElement('script')
 s.src=row.preview||'Data/BVH/'+uid+'.js';s.onload=()=>{ok(Uint8Array.fromBase64?Uint8Array.fromBase64(window.bvhData):Uint8Array.from(atob(window.bvhData),c=>c.charCodeAt(0)));window.bvhData=null;s.remove()};s.onerror=no;document.head.append(s)})}
 if(bytes&&bytes[0]===31&&bytes[1]===139){
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))
  bytes=new Uint8Array(await new Response(stream).arrayBuffer())
 }
 if(!bytes){
 const res=await fetch(row.raw,{credentials:'omit'});if(!res.ok)throw Error('HTTP '+res.status)
 bytes=new Uint8Array(await res.arrayBuffer())
 const pre=new TextEncoder().encode('blob '+bytes.length+'\0'),buffer=new Uint8Array(pre.length+bytes.length)
 buffer.set(pre);buffer.set(bytes,pre.length)
 const sha=[...new Uint8Array(await crypto.subtle.digest('SHA-1',buffer))].map(n=>n.toString(16).padStart(2,'0')).join('')
 if(sha!==row.blob)throw Error('文件校验未通过')
 }
 if(v!==version)return
 loaded.set(uid,bytes);while(loaded.size>4)loaded.delete(loaded.keys().next().value)
 const text=new TextDecoder().decode(bytes),res=row.format==="fbx"?fbxSkeleton(text,row.fps):row.nchan?readMotion(text,row):new BVHLoader().parse(text)
 if(mixer)mixer.stopAllAction()
 if(obj)sc.remove(obj)
 active=uid;obj=new T.Group();bones=res.skeleton.bones;const hip=bones[0]
 const follow=row.key==="HOLD"?bones[1]:hip;const group=new T.Group();if(row.axis==="Z")group.rotation.x=-Math.PI/2;group.add(hip);obj.add(group);sc.add(obj)
 clip=res.clip;rate=row.format==="fbx"?row.fps:1/Number(text.match(/Frame Time:\s*([.0-9e+-]+)/i)[1])
 mixer=new T.AnimationMixer(hip);action=mixer.clipAction(clip);action.play();setLoop();action.time=(row.cut_in||0)/rate;mixer.update(0)
 obj.updateMatrixWorld(true)
 let box=new T.Box3();for(const bone of bones)box.expandByPoint(bone.getWorldPosition(new T.Vector3()))
 const sz=box.getSize(new T.Vector3()),scale=row.key==='HOLD'?1:row.nchan?1.70/Math.max(row.span/row.scale,.01):1.76/Math.max(sz.y,sz.x*.6,.001,row.format==='fbx'?1.62:0)
 group.scale.setScalar(scale);group.position.y=-(row.anchor??box.min.y)*scale;const baseY=group.position.y,hipY=hip.position.y
 const parts=[]
 const hidden=new Set()
 if(row.key==='HOLD'){
  for(const prop of [...hip.children]){
   if(prop===follow)continue
   prop.traverse(x=>hidden.add(x))
   const tip=prop.children[0]?.children[0]
   if(!tip)continue
   const size=tip.position.clone()
   const geo=new T.BoxGeometry(2*Math.abs(size.x),2*Math.abs(size.y),2*Math.abs(size.z))
   const fill=new T.Mesh(geo,new T.MeshStandardMaterial({color:0x6ab8da,opacity:.23,transparent:true,depthWrite:false}))
   fill.add(new T.LineSegments(new T.EdgesGeometry(geo),new T.LineBasicMaterial({color:0x92dff1})))
   prop.add(fill)
  }
 }
 for(const bone of bones){
  if(hidden.has(bone))continue
  if(row.key==="HOLD"&&bone===hip)continue
  const joint=new T.Mesh(sphere,teal),limb=new T.Mesh(cyl,gold)
  obj.add(joint,limb);parts.push({bone,joint,limb})
 }
 const up=new T.Vector3(0,1,0),p1=new T.Vector3(),p2=new T.Vector3(),delta=new T.Vector3()
 updateBody=()=>{
 if(row.format==='fbx'){
 const h=(hip.position.y-hipY)*scale
 group.position.y=baseY-(h-T.MathUtils.clamp(h,-.2,.28))
 }
 if(row.nchan){
  group.position.set(0,0,0);group.updateMatrixWorld(true);follow.getWorldPosition(p1)
  const target=row.key==='EMOSIC'?1.38:.93
  const y=baseY+p1.y
  group.position.set(-p1.x,baseY+T.MathUtils.clamp(y,row.key==='EMOSIC'?.99:.18,target+.18)-y,-p1.z)
 }else{group.position.x=-hip.position.x*scale;group.position.z=-hip.position.z*scale}
 group.updateMatrixWorld(true)
 for(const {bone,joint,limb} of parts){
 bone.getWorldPosition(p1);
 if(row.format==='fbx'&&/HeadTop/.test(bone.userData.label||'')){
  bone.parent.getWorldPosition(p2);joint.position.lerpVectors(p1,p2,.55);joint.scale.set(.096,.123,.1);limb.visible=false;continue
 }
 joint.position.copy(p1);joint.scale.setScalar(bone.userData.head?.038:(bone.name==='Head'||/^head$/i.test(bone.userData.label||''))?.085:.032)
 limb.visible=bone!==follow;if(!limb.visible)continue
 bone.parent.getWorldPosition(p2);delta.subVectors(p1,p2)
 const len=delta.length();limb.visible=len>.001;if(!limb.visible)continue
 limb.position.lerpVectors(p1,p2,.5);limb.quaternion.setFromUnitVectors(up,delta.normalize())
 let rad=Math.min(.063,.018+.12*len);if((row.nchan||row.format==='fbx')&&/Hand(Thumb|Index|Middle|Ring|Pinky)/.test(bone.userData.label||'')){joint.scale.setScalar(.009);rad=.009};limb.scale.set(rad,len+(row.format==='fbx'?rad*.65:0),rad)
 }}
 row.seconds=clip.duration;row.frames=Math.round(rate*clip.duration)+1;now=row
 focus.set(0,.88,0);radius=4.3;reset();range.max=row.frames-1;btn.disabled=range.disabled=row.pose;pause(row.pose);draw()
 $('duration').textContent=row.seconds.toFixed(2)+' 秒 · '+Number(rate.toFixed(2))+' fps'
 $('kind').textContent=row.rig+(row.key==='EMOSIC'?' / 上半身 · ':' / 跟随髋部 · ')+(row.cached?'本地':row.key==='BCU'?'已含预览':'已校验')+(row.cut_in?' · 建议 '+row.cut_in+'–'+row.cut_out+' 帧':'')
 if(row.format==='fbx'){
 if(row.key==='Mixamo')$('en').textContent=row.en+' · '+(row.packs||[]).map(p=>p==='Individual'?'独立表演':p).join(' / ');
  if(row.cached){$('download').href=row.file;$('download').download=row.id+'.fbx'}
 else{$('download').removeAttribute('download');$('download').href=packLink(row);$('download').textContent='↓ '+row.package}
 $('download').hidden=false
 $('error').hidden=true;window.ready=uid;return
 }
 if(blobURL)URL.revokeObjectURL(blobURL)
 blobURL=URL.createObjectURL(new Blob([bytes]));$('download').href=blobURL;$('download').download=uid+'.bvh';$('download').hidden=false
 $('error').hidden=true;window.ready=uid
}
function info(row){
 $('serial').textContent=row.id;$('en').textContent=row.en||'无逐条描述';$('cn').textContent=row.cn
 $('fav').textContent=favs.has(row.id)?'★':'☆';$('lic').textContent=row.licence
 $('blend').hidden=row.format!=='glb';$('source').hidden=!row.url
 document.querySelectorAll('.item').forEach(e=>e.classList.toggle('selected',e.dataset.id===row.id))
 if(row.partner){$('en').textContent+=' · 配对 '+row.partner}
 $('en').title=row.note||row.en
 $('download').textContent='单条 '+row.format.toUpperCase()+' ↓'
}
function requestBVH(row,v,loadNow){
 if(obj)sc.remove(obj);obj=null;active='';action=null;playing=false;now=row;window.ready=null;range.value=0;time.textContent='—';btn.textContent='▶';btn.disabled=range.disabled=true
 $('duration').textContent=row.cached?'本地资源':'按需下载';$('kind').textContent=row.rig
 $('download').hidden=true;$('source').href=row.url;$('source').textContent='来源 ↗'
 $('error').hidden=false;$('error').replaceChildren()
 const go=()=>{$('error').textContent='正在载入 '+row.id+' …'
 openBVH(row,v).catch(e=>{if(v!==version)return;console.error(e);$('error').textContent='加载失败。可运行 python3 run.py fetch '+row.id+' 后刷新。'})}
 r.clear()
 if(row.package&&!row.cached&&row.format==='bvh'){
  if(loaded.has(row.id)||selectedPacks.has(row.package)){go();return}
  const box=$('error'),line=document.createElement('p'),a=document.createElement('a'),pick=document.createElement('button'),inp=document.createElement('input'),tip=document.createElement('small')
  line.textContent=row.package+' · '+(row.package_size/1e6).toFixed(1)+' MB'
  a.href=packLink(row);a.textContent='下载动作包 ↓';a.className='zip-link'
  pick.textContent='打开已下载的 ZIP';inp.type='file';inp.accept='.zip';inp.hidden=true
  pick.onclick=()=>inp.click()
  inp.onchange=async()=>{
   const f=inp.files[0];if(!f)return
   pick.disabled=true;tip.textContent='正在校验动作…'
   try{
    const raw=await unpack(row,f)
    if(v!==version)return
    selectedPacks.set(row.package,f);loaded.set(row.id,raw);go()
   }catch(e){tip.textContent='请检查文件，选择 '+row.package;pick.disabled=false;inp.value=''}
  }
  tip.textContent='选择原 ZIP 即可预览，无需解压。文件只在此设备读取。'
  box.append(line,a,pick,inp,tip);$('duration').textContent=row.seconds.toFixed(2)+' 秒 · '+row.fps.toFixed(2)+' fps'
  const pic=document.createElement('img');pic.src=row.thumb;pic.className='pack-pose';pic.alt=row.cn;box.prepend(pic)
  return
 }
 if(row.cached||row.key==='BCU'||loaded.has(row.id)||loadNow)go()
 else{let b=document.createElement('button');b.textContent='↓  获取并预览 BVH';b.onclick=go;$('error').append(b)}
}

function draw(){
 if(!obj||!action)return
 if(updateBody)updateBody()
 obj.updateMatrixWorld(true)
 let p=bones[0].getWorldPosition(new T.Vector3())
 shadow.position.x=p.x;shadow.position.z=p.z
 r.render(sc,cam)
 const t=action.time
 range.value=Math.round(t*rate);time.textContent=(Math.round(t*rate)+' / '+(now.frames-1)+' F')
}
function tick(t){requestAnimationFrame(tick);const dt=Math.min(.1,(t-clock)*.001);clock=t
 if(!action)return
 if(playing){mixer.update(dt*Number($('speed').value));if(action.paused)pause(true);draw()}}
requestAnimationFrame(tick);orbit.addEventListener('change',draw)
async function show(row,loadNow=false){
 const v=++version;const code=row.id[0]
 $('error').hidden=true
 info(row)
 if(row.format==='bvh'||row.format==='fbx')return requestBVH(row,v,loadNow)
 let bundle=await model(code);if(v!==version)return
 updateBody=null;rate=30;$('download').hidden=false
 if(mixer)mixer.stopAllAction()
 if(active!==code){
 if(obj)sc.remove(obj)
 obj=bundle.scene;active=code;sc.add(obj);bones=[]
 obj.traverse(m=>{if(m.isMesh){m.frustumCulled=false}
 if(m.isBone)bones.push(m)})
 bones.sort((a,b)=>Number(/^(hips|DEF-hips|Body)$/.test(b.name))-Number(/^(hips|DEF-hips|Body)$/.test(a.name)))
 mixer=new T.AnimationMixer(obj)
 }
 now=row;clip=bundle.animations.find(a=>a.name===row.en)
 action=mixer.clipAction(clip);action.reset().play();setLoop()
 let box=new T.Box3()
 for(let i=0;i<=8;i++){action.time=clip.duration*i/8;mixer.update(0);obj.updateMatrixWorld(true)
 for(let m of bones)box.expandByPoint(m.getWorldPosition(new T.Vector3()))}
 box.getCenter(focus);focus.y=Math.max(.48,focus.y+.065)
 radius=Math.max(code==='Q'?4.38:4.7,box.getSize(new T.Vector3()).length()*1.58)
 reset();range.max=row.frames-1;range.disabled=btn.disabled=row.pose
 action.reset().play();mixer.update(0);pause(row.pose);draw()
 $('cn').textContent=row.cn;$('en').textContent=row.en;$('serial').textContent=row.id
 $('kind').textContent=row.rig+'  /  '+row.bones+' 关节'
 $('duration').textContent=row.pose?'静态姿势':row.seconds.toFixed(2)+' 秒  ·  30 fps'
 $('download').href=row.file;$('download').download=row.file.split('/').pop()
 $('source').href=row.url;$('source').textContent=code==='Q'?'Quaternius ↗':'Kay Lousberg ↗'
 $('blend').href='Blender/'+code+'.blend'
 $('fav').textContent=favs.has(row.id)?'★':'☆'
 document.querySelectorAll('.item').forEach(e=>e.classList.toggle('selected',e.dataset.id===row.id))
 window.ready=row.id
}
const rank=a=>a.key==='BCU'&&a.en==='One_Hand_Pickup_01'?-1:a.round===3?(a.featured?0.2:1.05+a.position*.0001):a.id==='Q046'?-3:a.id==='CMU-26_09'?-2:a.id==='Q011'?-1:a.cached?(a.pose?3:a.key==='Mixamo'?-1:a.key==='BCU'&&a.en==='One_Hand_Pickup_01'?-1:a.format==='bvh'||a.key==='BCU'?1:2):4
const rows=window.rows.sort((a,b)=>rank(a)-rank(b)||(a.key==='Mixamo'&&b.key==='Mixamo'?(a.packs?.[0]==='Individual'?0:1)-(b.packs?.[0]==='Individual'?0:1)||a.cn.localeCompare(b.cn,'zh'):0))
const sourceChoice=$('rig')
for(const o of sourceChoice.options){
 if(o.value==='M'&&!rows.some(a=>a.key==='Mixamo'))o.hidden=true
 if(o.value&&o.value.length===1)o.textContent+=' · '+rows.filter(a=>a.id[0]===o.value).length
}
const mxPacks=[...new Set(rows.flatMap(a=>a.packs||[]))].sort()
const inPack=(a,p)=>p==='上批补选'?a.batch==='第二批':a.packs?.includes(p)
if(rows.some(a=>a.batch==='第二批'))mxPacks.unshift('上批补选')
for(const p of mxPacks){
 let o=document.createElement('option');o.value=p;o.textContent=(p==='Individual'?'独立表演':p)+' · '+rows.filter(a=>inPack(a,p)).length;$('pack').append(o)
}
$('pack').onchange=()=>refresh()
$('summary').textContent=rows.length.toLocaleString()+' 条索引　·　'+rows.filter(x=>x.cached).length+' 条本地　·　'+rows.filter(x=>x.pose).length+' 个姿势'
$('copy').onclick=async()=>{if(now){try{await navigator.clipboard.writeText(now.id);$('copy').textContent='已复制';setTimeout(()=>$('copy').textContent='复制编号',1000)}catch{prompt('动作编号',now.id)}}}
$('local').onchange=()=>refresh()
let favs=new Set(),category='',mark=false,filtered=[]
try{favs=new Set(JSON.parse(localStorage.motion_favs_v1||'[]'))
 for(const item of rows)if(item.aliases?.some(id=>favs.has(id)))favs.add(item.id)
}catch{}
function select(row,loadNow=false){show(row,loadNow).catch(e=>{console.error(e);$('error').hidden=false})}
function refresh(change=true){
 const words=$('query').value.trim().toLowerCase().replace(/捡起东西|捡东西|捡起|拿东西/g,' 拾取 ').replace(/弯腰|起身|走路|坐下|跑步|说话|跳跃|挥手|转身|向前|向后/g,' $& ').trim().split(/\s+/)
 $('pack').hidden=$('rig').value!=='M'
 let list=rows.filter(a=>($('pack').hidden||!$('pack').value||inPack(a,$('pack').value))&&(!$('local').checked||a.cached)&&(!$('rig').value||$('rig').value===a.id[0]||($('rig').value==='third'&&a.round===3)||($('rig').value==='open'&&(['MPI','STYLE','BCU','ACCAD'].includes(a.key)||a.round===3)))&&(!mark||favs.has(a.id))&&words.every(w=>[a.cn,a.en,a.id,a.key,a.format,a.licence,a.category,a.rig,a.keywords].join(' ').toLowerCase().includes(w)&&!(a.key==='STYLE'&&['行走','跑步'].includes(w)&&!a.cn.includes(w))))
 const literal=$('query').value.trim().toLowerCase()
 if(literal){const score=a=>a.id.toLowerCase()===literal||a.aliases?.some(x=>x.toLowerCase()===literal)?0:a.cn.toLowerCase()===literal?1:a.en.toLowerCase()===literal?2:a.cn.toLowerCase().includes(literal)?3:4
 list.sort((a,b)=>score(a)-score(b))}
 $('cats').replaceChildren()
 for(let c of ['',...new Set(rows.map(a=>a.category).filter(v=>v!=='静态姿势')),'静态姿势']){
 let b=document.createElement('button');b.textContent=c||'全部分类';b.className=category===c?'on':''
 b.onclick=()=>{category=c;refresh()};$('cats').append(b)
 }
 filtered=list.filter(a=>!category||a.category===category)
 $('total').textContent=filtered.length+' 项'
 $('list').replaceChildren()
 let end=0
 function more(){
 for(const a of filtered.slice(end,end+125)){
 const b=document.createElement('button');b.dataset.id=a.id;b.className='item'+(now?.id===a.id?' selected':'')
 const icon=document.createElement(a.format==='glb'||a.thumb?'img':'i')
 if(a.thumb)icon.src=a.thumb;else if(a.format==='glb')icon.src='Data/thumbs/'+a.id+'.webp';else icon.textContent=a.format.toUpperCase()
 const label=document.createElement('span'),t=document.createElement('strong'),desc=document.createElement('small'),dur=document.createElement('em')
 t.textContent=a.cn;desc.textContent=a.id+' · '+(a.en||'无逐条描述');b.title=(a.note||'')+' '+desc.textContent+' '+(a.packs||[]).join(' / ')
 dur.textContent=(favs.has(a.id)?'★ ':'')+(a.pose?'姿势':a.cached||a.key==='BCU'||selectedPacks.has(a.package)?a.seconds.toFixed(2)+'s':a.package?'↓ ZIP':'↓ 在线')
 label.append(t,desc);b.append(icon,label,dur)
 b.onclick=()=>select(a,true);$('list').append(b)}
 end+=125}
 more();$('list').onscroll=()=>{let l=$('list');if(end<filtered.length&&l.scrollHeight-l.scrollTop<l.clientHeight+200)more()}
 $('list').scrollTop=0
 if(!filtered.length)$('list').textContent='没有匹配项，右侧保留上次预览。试试清空筛选条件。'
 if(change&&filtered.length&&(!filtered.includes(now)||literal&&filtered[0]!==now))select(filtered[0])
}
function setLoop(){action.clampWhenFinished=true;action.setLoop($('loop').checked?T.LoopRepeat:T.LoopOnce,Infinity)}
$('loop').onchange=()=>{if(action)setLoop()}
function seek(n){if(!action)return;pause(true);action.paused=false;action.time=Math.max(0,Math.min(clip.duration,n/rate));mixer.update(0);draw()}
range.oninput=()=>seek(+range.value)
$('back').onclick=()=>seek(+range.value-1);$('next').onclick=()=>seek(+range.value+1)
btn.onclick=()=>{if(!action)return;if(action.paused||action.time>=clip.duration)action.reset().play();pause(playing)}
$('reset').onclick=()=>reset();$('front').onclick=()=>reset(0);$('side').onclick=()=>reset(Math.PI/2)
$('query').oninput=() =>refresh();$('rig').onchange=()=>refresh()
$('fav').onclick=()=>{if(!now)return;if(!favs.delete(now.id))favs.add(now.id)
 try{localStorage.motion_favs_v1=JSON.stringify([...favs])}catch{}
 $('fav').textContent=favs.has(now.id)?'★':'☆';refresh(false)}
$('stars').onclick=()=>{mark=!mark;$('stars').classList.toggle('on',mark);refresh()}
$('clear').onclick=()=>{$('local').checked=false;$('pack').value='';$('rig').value=$('query').value=category='';mark=false;$('stars').classList.remove('on');refresh()}
document.onkeydown=e=>{if(/INPUT|SELECT/.test(e.target.tagName))return
 if(e.code==='Space'){e.preventDefault();btn.click()}
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();seek(+range.value+(e.key==='ArrowLeft'?-1:1))}}
window.snapshot=async id=>{
 const a=rows.find(x=>x.id===id);await show(a);seek(.42*(a.frames-1))
 r.setSize(256,256,false);r.setPixelRatio(1);cam.aspect=1;cam.updateProjectionMatrix()
 reset(.6);draw();let url=r.domElement.toDataURL('image/webp',.89);resize();return url}
refresh(false);select(filtered.find(a=>a.id===location.hash.slice(1)||a.aliases?.includes(location.hash.slice(1)))||filtered.find(a=>a.en==='Talking At Watercooler'&&a.key==='Mixamo'&&$('rig').value==='M')||filtered.find(a=>a.id==='Q046')||filtered[0]||rows[0])
