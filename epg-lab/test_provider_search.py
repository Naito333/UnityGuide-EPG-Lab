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

    def test_registry_expansion(self):
        for call,market in [('KSL','Salt Lake City'),('KSTU','Salt Lake City'),('WABC','New York City')]:
            entry=dict(self.entry,callSigns=[call],stationMarkets=[market])
            self.assertEqual(search_links(entry)[0]['url'],'https://tv.youtube.com/search/'+call)
    def test_unknown_or_invalid_station(self):
        for call in ['ZZZZ','KUTV/other','KUTV-DT2']:
            self.assertEqual(search_links(dict(self.entry,callSigns=[call])),[])

    def test_shared_delivery_preserves_search_without_provider_index(self):
        from shared_delivery import split, pack_rows, select as select_pool
        entry=select([dict(self.entry,id='local',programs=[(0,30,'News')])])[0]
        pool=split([entry])
        self.assertEqual(pool['providers'],{})
        self.assertEqual(select_pool(pool)[0]['searchLinks'],entry['searchLinks'])
        row=dict(entry,id='combined',variants=[entry])
        packed=pack_rows([row],pool)[0]
        self.assertEqual(packed['variants'][0]['searchLinks'],entry['searchLinks'])
        self.assertNotIn('programs',packed['variants'][0])
