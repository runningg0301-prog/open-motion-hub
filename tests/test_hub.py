import unittest,sys,json,subprocess,tempfile,shutil,hashlib
from unittest.mock import patch
from motion_hub import catalog as c
class Tests(unittest.TestCase):
 def test_search(self):
  self.assertIn('CMU-26_09',[x['id'] for x in c.search('弯腰捡东西')])
  self.assertTrue(c.search('Q046',cached=True))
  self.assertEqual(c.search('Q046')[0]['cn'],'自然行走')
  self.assertFalse(c.search('Q001'))
  self.assertTrue(c.search('Q001',poses=True)[0]['pose'])
  self.assertFalse(c.search("' OR 1=1 --"))
  self.assertRaises(KeyError,c.get,'../test')
 def test_library(self):
  self.assertGreaterEqual(c.stats()['indexed'],2700)
  for row in c.entries():
   p=c.ROOT/row['file']
   if p.exists():
    raw=p.read_bytes();c.checked(row,raw)
    if row['format']=='bvh':self.assertGreater(c.bvh_info(raw)['fps'],0)
    elif row['format']=='fbx':
     import base64
     self.assertTrue(raw.startswith(b'Kaydara FBX Binary'))
     preview=base64.b64decode((c.ROOT/row['preview']).read_text().split('"')[1])
     if preview.startswith(b'\x1f\x8b'):preview=__import__('gzip').decompress(preview)
     self.assertEqual(hashlib.sha256(preview).hexdigest(),row['preview_sha256'])
     payload=json.loads(preview)
     self.assertEqual(len(payload['frames']),row['frames'])
     self.assertTrue(all(len(v)==row['bones']*3 for v in payload['frames']))
     for uid in row.get('aliases',[]):
      self.assertEqual(c.get(uid)['id'],row['id'])
    else:
     n=int.from_bytes(raw[12:16],'little')
     g=json.loads(raw[20:20+n]);self.assertEqual([a['name'] for a in g['animations']],[row['en']])
     self.assertTrue(g['skins'])
 def test_split(self):
  for uid in ('Q011','R037','P021'):
   row=c.get(uid);c.checked(row,c.seed(row))
 def test_import(self):
  with tempfile.TemporaryDirectory() as base:
   dest=c.Path(base)
   src=dest/'sample.bvh'
   src.write_text('HIERARCHY\nROOT Hips\n{\n OFFSET 0 0 0\n CHANNELS 3 Xposition Yposition Zposition\n End Site\n {\n OFFSET 0 1 0\n }\n}\nMOTION\nFrames: 2\nFrame Time: 0.03333333\n0 0 0\n0 1 0\n')
   with patch.object(c,'ROOT',dest),patch.object(c,'DB',dest/'index.sqlite'):
    (dest/'Data').mkdir();(dest/'Data/catalog.json').write_text('[]')
    (dest/'catalogs').mkdir();(dest/'catalogs/cmu.jsonl').write_text('')
    uid=c.add(src,'测试导入')['id']
    self.assertEqual(c.search('测试导入')[0]['id'],uid)
    self.assertTrue(c.fetch(uid)['path'].endswith('.bvh'))
    self.assertEqual(c.add(src,'测试导入')['id'],uid)
    self.assertEqual(c.stats()['indexed'],1)
 def test_stdio(self):
  requests=[('initialize',{}),('tools/list',{}),('tools/call',dict(name='search_motions',arguments=dict(query='自然行走'))),('tools/call',dict(name='get_motion',arguments=dict(id='Q046'))),('tools/call',dict(name='motion_stats')),('tools/call',dict(name='fetch_motion',arguments=dict(id='Q046')))]
  proc=subprocess.run([sys.executable,str(c.ROOT/'run.py'),'mcp'],input=''.join(json.dumps(dict(jsonrpc='2.0',id=i,method=m,params=p))+'\n' for i,(m,p) in enumerate(requests)),text=True,check=True,capture_output=True)
  results=[json.loads(r)['result'] for r in proc.stdout.splitlines()]
  self.assertEqual(len(results),6);self.assertEqual(len(results[1]['tools']),4)
  for r in results[2:]:self.assertFalse(r['isError'])
  self.assertIn('Q046',results[2]['content'][0]['text'])
