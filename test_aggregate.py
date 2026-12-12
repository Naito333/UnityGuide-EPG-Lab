import unittest,tempfile,gzip
from pathlib import Path
from aggregate import parse,merge,stamp,attributes,compare_schedules
class Tests(unittest.TestCase):
 def test_parse_merge(self):
    now=stamp('20261212020000 +0000'); xml='''<tv><channel id="x"><display-name>KUTV-DT</display-name></channel><channel id="y"><display-name>CBS</display-name></channel><programme channel="x" start="20261211190000 -0700" stop="20261211200000 -0700"><title>Example A</title></programme><programme channel="y" start="20261211190000 -0700" stop="20261211200000 -0700"><title>Wrong station</title></programme></tv>'''
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/'a.gz'; p.write_bytes(gzip.compress(xml.encode())); r,m=parse(p,[{'id':'kutv','aliases':['KUTV-DT']}],now,now+86400)
    self.assertEqual(m['matched'],1); self.assertEqual(r['kutv'],{(now,now+3600,'Example A')}); out,c=merge([({'id':'a','priority':2},r),({'id':'b','priority':1},{'kutv':{(now,now+3600,'Example B')}})]); self.assertEqual(c,1); self.assertEqual(out['kutv'][0]['title'],'Example A')
 def test_timestamp(self):
    self.assertEqual(stamp('20261101013000 -0600')+3600,stamp('20261101013000 -0700'))
 def test_diagnostic_not_match(self):
    now=stamp('20261212020000 +0000')
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/'feed.xml'; p.write_text('<tv><channel id="CNN.us"><display-name>CNN HD</display-name></channel></tv>')
      r,m=parse(p,[{'id':'cnn','name':'CNN','aliases':['CNN']}],now,now+86400)
    self.assertFalse(r); self.assertEqual(m['matched'],0); self.assertEqual(m['unmatched'][0]['candidates'][0]['feedId'],'CNN.us')
 def test_collision(self):
    now=stamp('20261212020000 +0000')
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/'feed.xml'; p.write_text('<tv><channel id="a"><display-name>CNN</display-name></channel><channel id="b"><display-name>CNN</display-name></channel></tv>')
      r,m=parse(p,[{'id':'cnn','name':'CNN','aliases':['CNN']}],now,now+86400)
    self.assertFalse(r); self.assertEqual(m['collisions'],['cnn']); self.assertEqual(m['matched'],0)
 def test_variant_attributes(self):
    self.assertEqual(attributes(['CNN HD'])['resolutions'],['HD'])
    self.assertEqual(attributes(['CNN'])['resolutions'],[])
    self.assertEqual(attributes(['HBO West UHD'])['feedLabels'],['west'])
 def test_schedule_comparison(self):
    a={(0,10,'A'),(10,20,'B'),(20,30,'C')}
    self.assertEqual(compare_schedules(a,a)['status'],'observed_equivalent')
    self.assertEqual(compare_schedules(a,{(0,10,'X'),(10,20,'B'),(20,30,'C')})['status'],'different')
    self.assertEqual(compare_schedules({(0,10,'A')},{(0,10,'A')})['status'],'insufficient_data')
 def test_variant_preservation(self):
    now=stamp('20261212020000 +0000')
    xml='<tv><channel id="sd"><display-name>CNN</display-name></channel><channel id="hd"><display-name>CNN</display-name><display-name>CNN HD</display-name></channel>'
    for fid in ['sd','hd']:
      for hour in range(2,5):
        xml+=f'<programme channel="{fid}" start="20261212{hour:02}0000 +0000" stop="20261212{hour+1:02}0000 +0000"><title>Example {hour}</title></programme>'
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/'feed.xml'; p.write_text(xml+'</tv>')
      r,m=parse(p,[{'id':'cnn','name':'CNN','aliases':['CNN']}],now,now+86400)
    self.assertEqual(len(r['cnn']),3)
    self.assertEqual(len(m['sharedSchedules']),1)
    self.assertEqual(len(m['variantCoverage']),2)
    self.assertEqual(m['variantComparisons'][0]['pairs'][0]['status'],'observed_equivalent')
 def test_discovery_and_provenance(self):
    now=stamp('20261212020000 +0000')
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/'feed.xml'; p.write_text('<tv><channel id="new"><display-name>New HD</display-name></channel><programme channel="new" start="20261212020000 +0000" stop="20261212030000 +0000"><title>Private title</title></programme></tv>')
      r,m=parse(p,[],now,now+86400,source={'id':'test'})
    self.assertFalse(r); self.assertTrue(m['discovered'][0]['current']); self.assertNotIn('Private title',str(m))
    records={'x':{(now,now+3600,'A')}}
    out,c=merge([({'id':'a','priority':2},records),({'id':'b','priority':1},records)])
    self.assertEqual(out['x'][0]['sources'],['a','b']); self.assertEqual(c,0)
 def test_conflict_analysis(self):
    d={}
    a={'id':'a','priority':2}; b={'id':'b','priority':1}
    out,c=merge([(a,{'x':{(0,10,'Private A'),(10,20,'Private B'),(20,30,'Private C'),(30,40,'Private D')}}),(b,{'x':{(0,10,'PRIVATE A'),(10,19,'Private B'),(20,30,'Other'),(31,39,'Other')}})],d,15)
    self.assertEqual(c,3)
    self.assertEqual(d['counts'],{'identical_records':1,'same_title_different_interval':1,'different_title_same_interval':1,'different_title_overlapping_interval':1})
    self.assertEqual(d['affectedChannels'],['x'])
    self.assertEqual(sum(x['current'] for x in d['details']),1)
    self.assertNotIn('Private',str(d))
    self.assertEqual(out['x'][0]['sources'],['a','b'])
 def test_provider_boundaries(self):
    now=stamp('20261212020000 +0000')
    channels=[{'id':'local-SLC-4','name':'KSTU','aliases':['KSTU-DT']},{'id':'syfy','name':'Syfy','aliases':['Syfy']},{'id':'pluto','name':'Pluto Sci-Fi','aliases':['Pluto Sci-Fi']}]
    xml='<tv><channel id="31207.Plex"><display-name>Fox Entertainment (Plex)</display-name><display-name>KSTU-DT</display-name></channel><channel id="1.PlutoTV"><display-name>Syfy</display-name></channel><channel id="2.PlutoTV"><display-name>Pluto Sci-Fi</display-name></channel>'
    for fid in ['31207.Plex','1.PlutoTV','2.PlutoTV']:
      xml+=f'<programme channel="{fid}" start="20261212020000 +0000" stop="20261212030000 +0000"><title>Same movie</title></programme>'
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/'feed.xml'; p.write_text(xml+'</tv>')
      r,m=parse(p,channels,now,now+86400,source={'id':'epgtalk-free'})
    self.assertEqual(set(r),{'pluto'}); self.assertEqual(len(m['blockedAssociations']),2)
    self.assertEqual(len(m['discovered']),2); self.assertTrue(all(x['current'] for x in m['discovered']))
 def test_local_subchannel_not_national(self):
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/'feed.xml'; p.write_text('<tv><channel id="x"><display-name>BUZZR</display-name></channel></tv>')
      r,m=parse(p,[{'id':'nat-62','name':'Buzzr','aliases':['Buzzr']}],0,100,source={'id':'epgtalk-local'})
    self.assertEqual(m['matched'],0); self.assertEqual(len(m['blockedAssociations']),1)
if __name__=='__main__': unittest.main()
