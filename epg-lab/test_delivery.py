import unittest,tempfile,json
from pathlib import Path
from delivery import export
class DeliveryTests(unittest.TestCase):
    def test_publish_and_recover(self):
        with tempfile.TemporaryDirectory() as tmp:
            d={'asOf':10,'markets':{'A':{}},'providerScope':{'selected':['plex'],'observedOnly':False,'includeUnknown':False},'entries':[{'programs':[(0,30,'A')]}],'consolidated':[]}
            r={'sources':[{'id':'a','status':'ok'}]}
            self.assertEqual(export(tmp,d,r)['status'],'published-private')
            p=Path(tmp)/'manifest.json'; first=json.loads(p.read_text()); d['asOf']=11
            self.assertTrue(export(tmp,d,r)['previousAvailable']); second=p.read_bytes()
            self.assertEqual(json.loads(second)['previous'],first['current'])
            self.assertEqual(export(tmp,d,{'sources':[]})['status'],'retained');self.assertEqual(p.read_bytes(),second)
            self.assertIn('await loadSnapshot()', (Path(tmp)/'index.html').read_text())
            d['markets']={'B':{}}
            with self.assertRaises(ValueError):export(tmp,d,r)
