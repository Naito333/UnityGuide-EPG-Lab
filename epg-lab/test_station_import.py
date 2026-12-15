import unittest,tempfile
from pathlib import Path
from station_import import import_rows
class ImportTests(unittest.TestCase):
 def test_merge_and_reject(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'input.csv';o=Path(d)/'output.csv'
   p.write_text('market,zone,call_sign,source\nExample,America/Chicago,KABC,fixture\n')
   import_rows(p,o);before=o.read_bytes();import_rows(p,o);self.assertEqual(before,o.read_bytes())
   p.write_text('city,zone,call_sign,source\nExample,America/Chicago,KABC,fixture\n')
   with self.assertRaises(ValueError):import_rows(p,o)
   self.assertEqual(before,o.read_bytes())
