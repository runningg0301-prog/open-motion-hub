import hashlib,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from motion_hub import catalog as c, packs

class PublicLibrary(unittest.TestCase):
 def test_packages(self):
  idx=packs.index(c.ROOT)
  self.assertEqual(len(idx),8940)
  seen=set()
  for a in c.entries():
   if a['key'] in {'CMU','Mixamo','LOCAL'} or a['format']=='glb':
    self.assertNotIn(a['id'],idx)
    continue
   name,size,offset,n=idx[a['id']]
   self.assertTrue(name.startswith(a['key']+'-'))
   self.assertLessEqual(offset+n,size)
   self.assertNotIn(a['id'],seen)
   seen.add(a['id'])
  self.assertEqual(seen,set(idx))
 def test_offline_install(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for folder in ('Data','catalogs','zips'):(root/folder).mkdir()
   (root/'Data/catalog.json').write_text('[]')
   (root/'catalogs/cmu.jsonl').write_text('')
   body=b'HIERARCHY\nROOT Hips\n{\n OFFSET 0 0 0\n CHANNELS 3 Xposition Yposition Zposition\n}\nMOTION\nFrames: 2\nFrame Time: 0.04\n0 0 0\n0 1 0\n'
   a=dict(id='A-123',key='ACCAD',file='Clips/ACCAD/A-123.bvh',format='bvh',cn='移动',en='Move',category='移动',pose=False,sha256=hashlib.sha256(body).hexdigest())
   (root/'catalogs/ACCAD.jsonl').write_text(json.dumps(a))
   pkg=root/'zips/ACCAD-01.zip'
   with zipfile.ZipFile(pkg,'w') as z:
    z.writestr(a['file'],body)
    z.writestr('../unlisted.txt','ignored')
   m={pkg.name:dict(sha256=packs.sha(pkg),size=pkg.stat().st_size,members={'A-123':[0,1]})}
   (root/'catalogs/packs.json').write_text(json.dumps(m))
   with patch.object(c,'ROOT',root),patch.object(c,'DB',root/'index.sqlite'):
    self.assertEqual(packs.install(['ACCAD'],pkg.parent)['installed'],1)
    self.assertEqual(packs.install(['all'],pkg.parent)['verified_existing'],1)
    self.assertEqual((root/a['file']).read_bytes(),body)
    self.assertFalse((root/'unlisted.txt').exists())
    self.assertTrue(c.get('A-123')['cached'])
    self.assertRaises(ValueError,packs.install,['UNKNOWN'])
    pkg.write_bytes(b'bad')
    self.assertRaises(ValueError,packs.archive,root,pkg.name,m[pkg.name],pkg.parent)
