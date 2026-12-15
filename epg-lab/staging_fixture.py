"""Generate synthetic-only V21 delivery assets; never fetch real EPG data."""
import json, time, hashlib
from pathlib import Path
from delivery import export
from regional import MARKETS

def build(root):
    root=Path(root)
    if root.exists() and not (root/'manifest.json').is_file(): raise ValueError('Existing output must contain a restored manifest')
    now=int(time.time()); start=now-now%1800
    entries=[]
    for i in range(86):
        market=['Salt Lake City','New York City'][i%2] if i<6 else None
        platform=['plex','pluto'][i%2]
        name=f'Synthetic Test Channel {i+1:03}'
        entries.append(dict(id=f'test-{i}',name=name,names=[name],feedId=f'synthetic-{i}',source='synthetic',platform=platform,market='Synthetic US',category='Test',geoKind='local' if market else 'unverified',stationMarkets=[market] if market else [],providerEvidence=[dict(provider=platform,status='synthetic')],programs=[[start+j*1800,start+(j+1)*1800,f'Test Program {i+1}-{j+1}',{'episode':f'Synthetic episode {j+1}'}] for j in range(24)]))
    data=dict(asOf=now,markets={m:MARKETS[m] for m in ['Salt Lake City','New York City']},providerScope=dict(selected=None,observedOnly=False,includeUnknown=False),providerLabels={'plex':'Plex (test)','pluto':'Pluto TV (test)'},entries=entries,consolidated=entries,register={'entries':[]},verified=False,marketCoverage={m:dict(expected=3,identified=3,current=3) for m in ['Salt Lake City','New York City']})
    result=export(root,data,{'sources':[{'id':'synthetic','status':'ok'}]})
    assert result['status']=='published-private'
    html=root/'index.html'; html.write_text(html.read_text().replace('UnityGuide · Private EPG lab','UnityGuide · V23 STAGING — SYNTHETIC DATA ONLY').replace('UnityGuide | Private EPG lab','UnityGuide | Synthetic staging'),encoding='utf-8')
    (root/'_headers').write_text('/*\n  Access-Control-Allow-Origin: https://unityguide.dlgustafson1.workers.dev\n  X-Content-Type-Options: nosniff\n/manifest.json\n  Cache-Control: no-cache\n/index.html\n  Cache-Control: no-cache\n/*.json\n  Cache-Control: public, max-age=0, must-revalidate\n',encoding='utf-8')
    files=list(root.iterdir()); assert len(files)<=20000 and all(p.is_file() and p.stat().st_size<=25*1024*1024 for p in files)
    manifest=json.loads((root/'manifest.json').read_text()); assert manifest['current']['sources']==['synthetic']
    for desc in [manifest['current']['catalog']]:
        raw=(root/desc['file']).read_bytes(); assert hashlib.sha256(raw).hexdigest()==desc['sha256']
        for f in json.loads(raw).values(): assert hashlib.sha256((root/f['file']).read_bytes()).hexdigest()==f['sha256']
    print(f'Synthetic staging: {len(files)} files; {result["activeFeeds"]} active feeds')
if __name__=='__main__':
    import sys
    build(sys.argv[1])
