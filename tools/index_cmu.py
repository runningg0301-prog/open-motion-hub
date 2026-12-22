"""Build the catalog from git ls-tree -r HEAD and the CMU text index."""
import re,json,sys,collections
from pathlib import Path
def read_index(tree,descriptions,commit):
 desc={}; subjects={}
 for line in Path(descriptions).read_text(encoding='utf-8-sig',errors='replace').splitlines():
  m=re.match(r'Subject #(\d+)\s+\((.*)\)',line,re.I)
  if m: subjects[int(m[1])]=m[2]
  m=re.match(r'\s*(\d+)[_\-](\d+)\s+(.+)',line)
  if m:desc[int(m[1]),int(m[2])]=m[3].strip()
 seen=set()
 for line in Path(tree).read_text().splitlines():
  info,file=line.split('\t');m=re.fullmatch(r'data/\d+/(\d+)_(\d+)\.bvh',file)
  if not m:continue
  key=int(m[1]),int(m[2]);uid='CMU-'+Path(file).stem
  assert uid not in seen;seen.add(uid)
  yield dict(id=uid,en=desc.get(key,''),subject=subjects.get(key[0],''),path=file,blob=info.split()[-1],rev=commit)
if __name__=='__main__':
 items=list(read_index(*sys.argv[1:]))
 print('BVH',len(items),'no title',sum(not a['en'] for a in items),'no subject',sum(not a['subject'] for a in items))
 Path('catalogs/cmu.jsonl').write_text(''.join(json.dumps(i,ensure_ascii=False)+'\n' for i in items))
