import tempfile, unittest
from pathlib import Path
from location_registry import compile_registry

class LocationRegistryTests(unittest.TestCase):
    def compile(self,z,c):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/'zip.csv',Path(tmp)/'county.csv'
            a.write_text('zip,county_fips,source\n'+z)
            b.write_text('county_fips,market,source\n'+c)
            return compile_registry(a,b,{'A':{},'B':{}})
    def test_leading_zero_and_same_market(self):
        d=self.compile('01234,01001,X\n01234,01003,X\n','01001,A,Y\n01003,A,Y\n')
        self.assertEqual(d['zips']['01234'],{'markets':['A'],'status':'matched'})
    def test_ambiguous(self):
        d=self.compile('01234,01001,X\n01234,01003,X\n','01001,A,Y\n01003,B,Y\n')
        self.assertEqual(d['zips']['01234']['status'],'ambiguous')
    def test_missing_county(self):
        d=self.compile('01234,01001,X\n01234,01003,X\n','01001,A,Y\n')
        self.assertEqual(d['zips']['01234']['status'],'unmapped')
    def test_invalid(self):
        with self.assertRaises(ValueError): self.compile('1234,01001,X\n','01001,A,Y\n')
        with self.assertRaises(ValueError): self.compile('01234,01001,X\n','01001,C,Y\n')
