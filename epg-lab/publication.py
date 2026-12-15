"""Publication-only staging path. Private validation remains unchanged."""
import json, re, subprocess, sys, tempfile, time
from pathlib import Path
from staging_lifecycle import fetch, verify, LIMIT
from delivery import export
from testguide import bundle
from aggregate import parse
from directory import stable
from regional import MARKETS

SOURCE='starlite-tv'
URL='https://starlitetv.com/api/feeds/xmltv.xml?hours=72'
TERMS='https://starlitetv.com/developers'

def eligible(sources):
    return [s for s in sources if s['id']==SOURCE and s['url']==URL and s.get('enabled') and s.get('productionStatus')=='approved' and s.get('termsReference')==TERMS]

def asset(root,d,read):
    n=d['file']
    if not re.fullmatch(r'[a-z0-9-]+\.json',n) or n=='manifest.json': raise ValueError('Unsafe asset name')
    raw=verify(read(n),d); (root/n).write_bytes(raw); return raw

def restore(root,read=fetch):
    root.mkdir(exist_ok=False)
    m=json.loads(read('manifest.json')); s=m['current']
    if m['schema']!=1: raise ValueError('Unsupported manifest')
    if s['sources']==['synthetic']: return None # deliberate one-time transition; never mix test data into live guide
    if s['sources']!=[SOURCE]: raise ValueError('Unexpected source')
    for d in json.loads(asset(root,s['catalog'],read)).values(): asset(root,d,read)
    m['previous']=None; (root/'manifest.json').write_text(json.dumps(m)); return s

def make_data(path,source,now):
    schedules={}; _,metrics=parse(path,[],now,now+7*86400,{},source,schedules)
    entries=[]
    for item in metrics['discovered']:
        fid=item['feedId']; match=re.fullmatch(r'([a-z0-9-]+)\.starlite',fid)
        if not match: raise ValueError('Unexpected channel identity: '+fid)
        programs=schedules.get(stable(SOURCE,fid),[])
        if not any(p[0]<=now<p[1] for p in programs): raise ValueError('Missing current schedule: '+fid)
        if max(p[1] for p in programs)<now+21600: raise ValueError('Insufficient future schedule: '+fid)
        names=[n for n in item['names'] if not n.isdigit()]; name=names[0] if names else fid
        entries.append(dict(id=stable(SOURCE,fid),name=name,names=names,feedId=fid,source=SOURCE,platform='starlite',market='Streaming',country='US',category='FAST',geoKind='unverified',stationMarkets=[],providerEvidence=[dict(provider='starlite',status='official source')],links=[dict(provider='Starlite TV',url='https://starlitetv.com/#ch='+match[1])],programs=programs))
    if not entries or len(entries)!=metrics['inventoryCount'] or metrics['invalid']: raise ValueError('Incomplete or invalid feed')
    return dict(asOf=now,markets=MARKETS,providerScope=dict(selected=None,observedOnly=False,includeUnknown=False),providerLabels={'starlite':'Starlite TV'},entries=entries,consolidated=entries,register={'entries':[]},verified=False,marketCoverage={},attribution={'name':'Starlite TV','url':'https://starlitetv.com','terms':TERMS})

def validate(root,read=None):
    files=list(root.iterdir());
    if len(files)>20000 or any(not p.is_file() or p.stat().st_size>LIMIT for p in files): raise ValueError('Free asset limit exceeded')
    m=json.loads((root/'manifest.json').read_bytes()); read=read or (lambda n:(root/n).read_bytes())
    if m['schema']!=1 or not m['current']: raise ValueError('Invalid manifest')
    for s in (m['current'],m.get('previous')):
        if not s: continue
        if s['sources']!=[SOURCE] or not s['activeFeeds']: raise ValueError('Unapproved snapshot')
        for d in json.loads(verify(read(s['catalog']['file']),s['catalog'])).values(): verify(read(d['file']),d)
    return m

def prepare(root):
    sources=eligible(json.loads(Path('sources.json').read_text()))
    if len(sources)!=1: raise ValueError('No approved publication source')
    old=restore(root)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'feed.xml'
        subprocess.run(['curl','--fail','--silent','--show-error','--max-time','90','--max-filesize',str(LIMIT),'--output',str(path),URL],check=True)
        data=make_data(path,sources[0],int(time.time()))
    if old and (data['asOf']<=old['asOf'] or len(data['entries'])<old['activeFeeds']): raise ValueError('Older or reduced coverage; retain existing publication')
    result=export(root,data,{'sources':[{'id':SOURCE,'status':'ok'}]})
    if result['status']!='published-private': raise ValueError('Publication rejected')
    html=root/'index.html'; html.write_text(html.read_text().replace('UnityGuide · Private EPG lab','UnityGuide · Live programming staging').replace('<header>','<p>Schedule data: <a style="color:#8edac5" href="https://starlitetv.com">Starlite TV</a> · <a style="color:#8edac5" href="https://starlitetv.com/developers">Feed documentation</a></p><header>',1),encoding='utf-8')
    (root/'_headers').write_text('/*\n  Access-Control-Allow-Origin: https://unityguide.dlgustafson1.workers.dev\n  X-Content-Type-Options: nosniff\n  Cache-Control: no-cache\n')
    validate(root); print('Publication ready:',len(data['entries']),'channels')

if __name__=='__main__':
    root=Path('staging-assets')
    if sys.argv[1]=='prepare': prepare(root)
    elif sys.argv[1]=='verify':
        if json.loads(fetch('manifest.json'))!=validate(root,fetch): raise ValueError('Remote manifest differs')
        print('Published real programming verified')
    else: raise ValueError('Unknown mode')
