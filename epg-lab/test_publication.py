import unittest,tempfile,json,time
from pathlib import Path
from publication import eligible,make_data,validate,restore,SOURCE,URL,TERMS
from delivery import export
class PublicationTest(unittest.TestCase):
 def test_gate(self):
  s=dict(id=SOURCE,url=URL,enabled=True,productionStatus='approved',termsReference=TERMS)
  self.assertEqual(eligible([s,{**s,'id':'other'},{**s,'productionStatus':'pending review'}]),[s])
 def test_pipeline(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'feed'; now=1797300000
   from datetime import datetime,timezone
   fmt=lambda t:datetime.fromtimestamp(t,timezone.utc).strftime('%Y%m%d%H%M%S +0000')
   p.write_text('<tv><channel id="action.starlite"><display-name>Action</display-name></channel>'+''.join(f'<programme channel="action.starlite" start="{fmt(now-60+i*3600)}" stop="{fmt(now-60+(i+1)*3600)}"><title>Test {i}</title></programme>' for i in range(8))+'</tv>')
   data=make_data(p,{'id':SOURCE},now); self.assertEqual(len(data['entries']),1)
   self.assertEqual(data['entries'][0]['links'][0]['url'],'https://starlitetv.com/#ch=action')
   root=Path(tmp)/'assets'; export(root,data,{'sources':[{'id':SOURCE,'status':'ok'}]}); validate(root)
   second=Path(tmp)/'next'; restore(second,lambda n:(root/n).read_bytes()); data['asOf']+=1; export(second,data,{'sources':[{'id':SOURCE,'status':'ok'}]}); self.assertIsNotNone(validate(second)['previous'])
   with self.assertRaises(ValueError): make_data(p,{'id':SOURCE},now+86400)
