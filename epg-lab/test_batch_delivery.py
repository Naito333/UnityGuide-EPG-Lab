import unittest,tempfile,json
from pathlib import Path
from batch_delivery import packs
from delivery import export
class BatchTests(unittest.TestCase):
 def test_packs(self):
  schedules={str(i):[[0,30,str(i)]] for i in range(40)}
  parts,lookup=packs({'schedules':schedules});self.assertEqual(len(parts),3)
  self.assertEqual({k:parts[v][k] for k,v in lookup.items()},schedules)
 def test_manifest_and_cleanup(self):
  import os,time
  e={'id':'a','programs':[[0,30,'A']]};d={'asOf':10,'markets':{},'providerScope':{'selected':[],'observedOnly':False,'includeUnknown':False},'entries':[e],'consolidated':[e]};r={'sources':[{'id':'a','status':'ok'}]}
  with tempfile.TemporaryDirectory() as t:
   export(t,d,r);m=json.loads(Path(t,'manifest.json').read_text());self.assertNotIn('files',m['current']);self.assertTrue(Path(t,m['current']['catalog']['file']).exists())
   d['asOf']=11;export(t,d,r);d['asOf']=12
   orphan=Path(t,'pack-'+'a'*64+'-'+'b'*64+'.json');orphan.write_text('{}');os.utime(orphan,(time.time()-22000,)*2)
   self.assertGreaterEqual(export(t,d,r)['removedFiles'],1);self.assertFalse(orphan.exists())
