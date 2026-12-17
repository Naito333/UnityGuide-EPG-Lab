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
        a=self.feed('113452.PlutoTV','pluto',[(0,30,'Match Game')]); b=self.feed('93430.Plex','plex',[(0,30,'Other')]); self.assertEqual(len(consolidate([a,b])),1); self.assertEqual(len(consolidate([a,b])[0]['variants']),2)

    def test_nine_buzzr(self):
        from consolidation import BUZZR
        feeds=[dict(id=str(i),source=s,feedId=f,name='BUZZR',names=['BUZZR'],platform=None,programs=[(0,30,'A'),(30,60,'B'),(60,90,'C')] if i else []) for i,(s,f) in enumerate(sorted(BUZZR))]
        row=consolidate(feeds,now=15)[0]; self.assertEqual(len(consolidate(feeds)),1); self.assertEqual(len(row["variants"]),9); self.assertTrue(row['programs'])
    def test_unreviewed_independent(self):
        a=self.feed('other','plex',[(0,30,'A')]); b=self.feed('another','pluto',[(0,30,'A')]); self.assertEqual(len(consolidate([a,b])),2)

    def test_unreviewed_name_does_not_get_watch_link(self):
        a=self.feed('unknown','plex',[(0,30,'A')])
        self.assertEqual(consolidate([a],False)[0]['links'],[])

    def test_conflicting_provider_link_excluded(self):
        a=self.feed('113452.PlutoTV','pluto',[(0,30,'A'),(30,60,'B')])
        b=self.feed('93430.Plex','plex',[(0,30,'Other')])
        row=consolidate([a,b],now=15)[0]
        self.assertEqual({l['provider'] for l in row['links']},{'pluto'})
        self.assertTrue(next(v for v in row['variants'] if v['platform']=='plex')['links'])

    def test_matching_provider_link_retained(self):
        programs=[(0,30,'A'),(30,60,'B'),(60,90,'C')]
        a=self.feed('113452.PlutoTV','pluto',programs)
        b=self.feed('93430.Plex','plex',programs)
        self.assertEqual({l['provider'] for l in consolidate([a,b],now=15)[0]['links']},{'plex','pluto'})
