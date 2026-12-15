import unittest
from shared_delivery import split,select,pack_rows
class SharedTests(unittest.TestCase):
    def test_shared_and_scope(self):
        a={'id':'a','programs':[[0,30,'A']],'geoKind':'local','stationMarkets':['A'],'providerEvidence':[{'provider':'plex'}]}
        b={**a,'id':'b','geoKind':'national','providerEvidence':[{'provider':'pluto'}]}
        pool=split([a,b]);self.assertEqual(len(pool['schedules']),1)
        self.assertEqual(select(pool,'B'),[b]);self.assertEqual(select(pool,'A',['plex']),[a]);self.assertEqual(select(pool,'A',['pluto']),[b])
        rows=pack_rows([{**a,'variants':[a,b]}],pool);self.assertNotIn('programs',rows[0]);self.assertEqual(rows[0]['schedule'],rows[0]['variants'][1]['schedule'])
