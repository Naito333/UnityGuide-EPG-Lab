import unittest,tempfile,zipfile,json
from pathlib import Path
from geographic_maintenance import audit,gazetteer
class GeographicMaintenanceTest(unittest.TestCase):
 def test_audit(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t); g=p/'g.zip'; r=p/'r.txt'; out=p/'out'
   with zipfile.ZipFile(g,'w') as z: z.writestr('counties.txt','USPS|GEOID|NAME\nUT|49001|Example\n')
   r.write_text('GEOID_ZCTA5_20|GEOID_COUNTY_20|AREALAND_PART\n01234|49001|1\n|49001|2\n01235|49003|3\n')
   result=audit(g,r,out)
   self.assertEqual(result['intersections'],2)
   self.assertEqual(result['skipped_without_zcta'],1)
   self.assertEqual(result['relationshipCountiesAbsentFromGazetteer'],['49003'])
   self.assertFalse((out/'location-registry.candidate.json').exists())
   self.assertEqual(json.loads((out/'geographic-audit.json').read_text()),result)
 def test_invalid_gazetteer(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'g.zip'
   with zipfile.ZipFile(p,'w') as z: z.writestr('bad.txt','USPS|GEOID|NAME\nUT|bad|Example\n')
   with self.assertRaises(ValueError): gazetteer(p)
