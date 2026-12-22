import struct,json,copy
def pack(g,data,anims):
 g={**g,'animations':anims}
 # Remove detached handheld props in every exported Rogue clip.
 nodes=copy.deepcopy(g['nodes']);g['nodes']=nodes
 for n in nodes:
  if n['name'] in ['Knife','Knife_Offhand','1H_Crossbow','2H_Crossbow','Throwable']:n.pop('mesh',None)
 g=copy.deepcopy(g);acc={};views={}
 def ptr(o,k,table):
  if k in o:o[k]=table.setdefault(o[k],len(table))
 meshes={}
 for n in g['nodes']:ptr(n,'mesh',meshes)
 g['meshes']=[g['meshes'][i] for i in meshes]
 for mesh in g['meshes']:
  for p in mesh['primitives']:
   ptr(p,'indices',acc)
   for k in p['attributes']:ptr(p['attributes'],k,acc)
 for s in g['skins']:ptr(s,'inverseBindMatrices',acc)
 for a in g['animations']:
  for s in a['samplers']:ptr(s,'input',acc);ptr(s,'output',acc)
 g['accessors']=[g['accessors'][i] for i in acc]
 for v in g['accessors']+g.get('images',[]):ptr(v,'bufferView',views)
 g['bufferViews']=[g['bufferViews'][i] for i in views]
 b=bytearray()
 for v in g['bufferViews']:
  j=v.get('byteOffset',0);v['byteOffset']=len(b);b+=data[j:j+v['byteLength']];b+=b'\0'*(-len(b)%4)
 g['buffers']=[{'byteLength':len(b)}]
 j=json.dumps(g,separators=(',',':')).encode();j+=b' '*(-len(j)%4)
 return struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(b),len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b
