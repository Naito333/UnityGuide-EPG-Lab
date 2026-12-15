import unittest,tempfile
from pathlib import Path
from market_registry import load_registry,coverage
class RegistryTests(unittest.TestCase):
 def test_import(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'markets.csv';p.write_text('market,zone,call_sign,source\nExample,America/Chicago,KABC,fixture\nExample,America/Chicago,KABC,fixture\n')
   self.assertEqual(load_registry(p,{})['Example']['stations'],'KABC')
   p.write_text('market,zone,call_sign,source\nExample,America/Chicago,KABC,\n')
   with self.assertRaises(ValueError):load_registry(p,{})
 def test_coverage(self):
  m={'Example':{'stations':'KABC KDEF KGHI'}}
  e=[{'stationMarkets':['Example'],'callSigns':['KABC'],'programs':[(0,20,'x')]},{'stationMarkets':['Example'],'callSigns':['KDEF'],'programs':[]}]
  self.assertEqual(coverage(e,m,10)['Example'],{'expected':3,'identified':2,'current':1,'missing':['KGHI'],'withoutCurrent':['KDEF']})
