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
 def test_multi_source(self):
  from publication import collect,ALLOWED
  from datetime import datetime,timezone
  import gzip
  now=1797300000
  fmt=lambda t:datetime.fromtimestamp(t,timezone.utc).strftime('%Y%m%d%H%M%S +0000')
  sources=eligible(json.loads(Path('sources.json').read_text()))
  self.assertEqual({s['id'] for s in sources},ALLOWED)
  with tempfile.TemporaryDirectory() as tmp:
   paths={}
   for s in sources:
    sid=s['id']; fid='action.starlite' if sid==SOURCE else sid+'.test'; p=Path(tmp)/sid; paths[sid]=p
    xml='<tv><channel id="'+fid+'"><display-name>'+sid+'</display-name></channel>'+''.join(f'<programme channel="{fid}" start="{fmt(now-60+i*3600)}" stop="{fmt(now-60+(i+1)*3600)}"><title>Test {i}</title></programme>' for i in range(8))+'</tv>'
    p.write_bytes(xml.encode() if sid==SOURCE else gzip.compress(xml.encode()))
   data=collect(sources,paths,now); self.assertEqual(len(data['entries']),6)
   self.assertEqual(len(data['attribution']),6)
   root=Path(tmp)/'assets'; export(root,data,{'sources':[{'id':s['id'],'status':'ok'} for s in sources]}); validate(root)
   second=Path(tmp)/'next'; restore(second,lambda n:(root/n).read_bytes()); data['asOf']+=1; export(second,data,{'sources':[{'id':s['id'],'status':'ok'} for s in sources]}); self.assertIsNotNone(validate(second)['previous'])
   with self.assertRaises(ValueError): collect(sources,paths,now+86400)

 def test_remote_readiness(self):
  import subprocess
  from publication import verify_publication
  from delivery import encode
  import hashlib
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   def put(name,value):
    raw=encode(value); (root/name).write_bytes(raw)
    return dict(file=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
   asset=put('entries-test.json',[])
   current=put('catalog-current.json',{'entries':asset})
   previous=put('catalog-previous.json',{'entries':asset})
   manifest=dict(schema=1,current=dict(sources=[SOURCE],activeFeeds=1,catalog=current),previous=dict(sources=[SOURCE],activeFeeds=1,catalog=previous))
   put('manifest.json',manifest)
   failures=[True]
   def read(name):
    if name==previous['file'] and failures:
     failures.pop()
     raise subprocess.CalledProcessError(22,['curl',name])
    return (root/name).read_bytes()
   waits=[]
   self.assertEqual(verify_publication(root,read,attempts=2,sleep=waits.append),manifest)
   self.assertEqual(waits,[30])
   def missing(name):
    if name==previous['file']: raise subprocess.CalledProcessError(22,['curl',name])
    return (root/name).read_bytes()
   with self.assertRaisesRegex(ValueError,'catalog-previous'):
    verify_publication(root,missing,attempts=2,sleep=lambda _:None)
