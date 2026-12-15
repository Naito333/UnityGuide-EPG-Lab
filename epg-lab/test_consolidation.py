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

    def test_eight_buzzr(self):
        from consolidation import BUZZR
        feeds=[dict(id=str(i),source=s,feedId=f,name='BUZZR',names=['BUZZR'],platform=None,programs=[(0,30,'A'),(30,60,'B'),(60,90,'C')] if i else []) for i,(s,f) in enumerate(sorted(BUZZR))]
        row=consolidate(feeds,now=15)[0]; self.assertEqual(len(consolidate(feeds)),1); self.assertEqual(len(row['variants']),9); self.assertTrue(row['programs'])
    def test_unreviewed_independent(self):
        a=self.feed('other','plex',[(0,30,'A')]); b=self.feed('another','pluto',[(0,30,'A')]); self.assertEqual(len(consolidate([a,b])),2)

    def test_automatic_and_conflicting(self):
        a=self.feed('other','plex',[(0,30,'A'),(30,60,'B'),(60,90,'C')]); b=self.feed('another','pluto',a['programs']); c=self.feed('third','tubi',[(0,30,'X'),(30,60,'Y'),(60,90,'Z')]); d=self.feed('empty','plex',[])
        rows=consolidate([a,b,c,d]); self.assertEqual(len(rows),3); self.assertEqual(max(len(r.get('members',[])) for r in rows),2)
    def test_episode_conflict(self):
        a=self.feed('other','plex',[(i,i+30,'A',{'episode':'One'}) for i in (0,30,60)]); b=self.feed('another','pluto',[(i,i+30,'A',{'episode':'Two'}) for i in (0,30,60)]); self.assertEqual(len(consolidate([a,b])),2)
    def test_resolution_preserved(self):
        a=self.feed('other','plex',[(0,30,'A'),(30,60,'B'),(60,90,'C')]); b=self.feed('another','pluto',a['programs']); b['resolutions']=['HD']; self.assertEqual(len(consolidate([a,b])),2)
