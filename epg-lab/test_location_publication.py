import unittest, tempfile, json
from pathlib import Path
from location_registry import load_optional

class LocationPublicationTests(unittest.TestCase):
    def test_optional_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'location-registry.json'
            self.assertIsNone(load_optional(p, {'A':{}}))
            data={'schema':1,'sources':['reviewed fixture'],'zips':{'01234':{'status':'matched','markets':['A']}}}
            p.write_text(json.dumps(data))
            self.assertEqual(load_optional(p, {'A':{}}),data)
            with self.assertRaises(ValueError): load_optional(p, {'B':{}})
    def test_ambiguous_not_single(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'location-registry.json'
            p.write_text(json.dumps({'schema':1,'sources':['fixture'],'zips':{'01234':{'status':'ambiguous','markets':['A']}}}))
            with self.assertRaises(ValueError): load_optional(p, {'A':{}})
