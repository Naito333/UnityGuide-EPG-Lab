import unittest,tempfile,json
from pathlib import Path
from delivery import export
class SelectiveTests(unittest.TestCase):
 def test_objects(self):
  e={'id':'a','programs':[[0,30,'A']],'geoKind':'national','providerEvidence':[{'provider':'plex'}]}
  d={'asOf':10,'markets':{'A':{}},'providerScope':{'selected':['plex'],'observedOnly':False,'includeUnknown':False},'entries':[e,{**e,'id':'b'}],'consolidated':[e]}
  with tempfile.TemporaryDirectory() as t:
   r=export(t,d,{'sources':[{'id':'a','status':'ok'}]});self.assertEqual(r['scheduleObjectCount'],1);self.assertNotIn('schedules',r['files']);self.assertIn('getSchedule(selected).then',Path(t,'index.html').read_text())
