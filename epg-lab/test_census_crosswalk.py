import tempfile, unittest, csv
from pathlib import Path
from census_crosswalk import convert
from location_registry import compile_registry

class CensusTests(unittest.TestCase):
    def test_conversion_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b,c = [Path(tmp)/x for x in ('raw','zip.csv','county.csv')]
            a.write_text('GEOID_ZCTA5_20|GEOID_COUNTY_20|AREALAND_PART\n01234|01001|5\n01234|01003|8\n01234|01005|0\n01234|01001|5\n')
            self.assertEqual(convert(a,b),2)
            c.write_text('county_fips,market,source\n01001,A,reviewed\n01003,B,reviewed\n')
            self.assertEqual(compile_registry(b,c,{'A':{},'B':{}})['zips']['01234']['status'],'ambiguous')
    def test_wrong_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/'raw',Path(tmp)/'out'
            a.write_text('wrong|columns\n1|2\n')
            with self.assertRaises(ValueError): convert(a,b)
            self.assertFalse(b.exists())

    def test_blank_zcta_and_invalid_identifiers(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/'raw',Path(tmp)/'out'
            header = 'GEOID_ZCTA5_20|GEOID_COUNTY_20|AREALAND_PART\n'
            a.write_text(header+'|01001|5\n01234|01001|8\n')
            stats = {}
            self.assertEqual(convert(a,b,diagnostics=stats),1)
            self.assertEqual(stats['skipped_without_zcta'],1)
            for invalid in ('abc|01001|5','01234||5','|01001|-1'):
                a.write_text(header+invalid+'\n')
                with self.assertRaises(ValueError): convert(a,b)
