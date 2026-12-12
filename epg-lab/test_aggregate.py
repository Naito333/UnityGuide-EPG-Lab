import unittest,tempfile,gzip
from pathlib import Path
from aggregate import parse,merge,stamp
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
if __name__=='__main__': unittest.main()
