import unittest
from station_identity import parse
from regional import classify
class StationIdentityTests(unittest.TestCase):
    def test_variants(self):
        self.assertEqual(parse('KSL-DT2'),('KSL',2))
        self.assertEqual(parse('K07AAD-D'),('K07AAD',None))
        self.assertEqual(parse('WABC-LD'),('WABC',None))
    def test_reject(self):
        for name in ('DNU KSL-DT','KSL News','CBET-DT','KSL-DT2 extra'):
            self.assertIsNone(parse(name))
    def test_geography_not_program_identity(self):
        a=classify({'feedId':'KSL-DT2.us_locals1'})
        self.assertEqual(a['stationMarkets'],['Salt Lake City'])
        self.assertEqual(classify({'feedId':'KSL-DT2.us_locals1','platform':'plex'})['stationMarkets'],[])
