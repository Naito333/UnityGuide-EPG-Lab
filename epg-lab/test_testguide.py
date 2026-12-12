import unittest,tempfile
from pathlib import Path
from aggregate import parse
from directory import stable
from testguide import bundle,write_guide
class GuideTests(unittest.TestCase):
    def test_independent_schedules_and_safe_html(self):
        xml='<tv><channel id="a"><display-name>Same</display-name></channel><channel id="b"><display-name>Same</display-name></channel><programme channel="a" start="20260101000000 +0000" stop="20260101010000 +0000"><title>&lt;/script&gt;</title></programme><programme channel="b" start="20260101000000 +0000" stop="20260101010000 +0000"><title>Other</title></programme></tv>'
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'feed.xml';p.write_text(xml); schedules={}; source={'id':'s','coverage':'National'}
            parse(p,[],1767225600,1767229200,source=source,private_schedules=schedules)
            self.assertEqual(len(schedules),2)
            entries=[{'id':stable('s',f),'source':'s'} for f in ('a','b')]
            data=bundle({'asOf':1767225600,'candidateDirectory':{'entries':entries},'verificationRegister':{'entries':[]}},schedules,[source]);self.assertEqual(len(data['entries']),2)
            out=Path(tmp)/'guide.html';m=write_guide(out,data);self.assertEqual(m['programs'],2);self.assertIn('\\u003c/script\\u003e',out.read_text())
