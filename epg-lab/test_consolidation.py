import unittest
from consolidation import consolidate,title_key
class ConsolidationTests(unittest.TestCase):
    def feed(self,id,platform,programs):
        return dict(id=id,source='epgtalk-free',feedId=id,name='BUZZR ('+platform+')',names=['BUZZR'],platform=platform,programs=programs)
    def test_new_marker(self):
        self.assertEqual(title_key('Cuomo [NEW]'),title_key('Cuomo'))
    def test_shared(self):
        a=self.feed('113452.PlutoTV','pluto',[(0,30,'Match Game')]); b=self.feed('93430.Plex','plex',[(0,30,'Match Game'),(30,60,'Super Password')]); self.assertEqual(len(consolidate([a,b])),1); self.assertEqual(len(consolidate([a,b])[0]['programs']),2)
    def test_conflict(self):
        a=self.feed('113452.PlutoTV','pluto',[(0,30,'Match Game')]); b=self.feed('93430.Plex','plex',[(0,30,'Other')]); self.assertEqual(len(consolidate([a,b])),2)
