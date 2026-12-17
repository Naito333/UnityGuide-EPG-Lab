import unittest
from providers import search_links, select
class ProviderSearchTests(unittest.TestCase):
    def setUp(self):
        self.entry=dict(geoKind='local',callSigns=['KUTV'],stationMarkets=['Salt Lake City'])
    def test_confirmed_search(self):
        self.assertEqual(search_links(self.entry)[0]['url'],'https://tv.youtube.com/search/KUTV')
        self.assertEqual(search_links(self.entry)[0]['availability'],'unverified')
    def test_fast_and_wrong_market_rejected(self):
        self.assertEqual(search_links(dict(self.entry,platform='pluto')),[])
        self.assertEqual(search_links(dict(self.entry,stationMarkets=['Chicago'])),[])
    def test_ambiguous_station_rejected(self):
        self.assertEqual(search_links(dict(self.entry,callSigns=['KUTV','KSL'])),[])
    def test_search_not_availability(self):
        self.assertEqual(select([self.entry],providers=['youtube-tv']),[])
        self.assertEqual(select([self.entry])[0]['providerEvidence'],[])
