"""Publication-only staging path. Private validation remains unchanged."""
import json, re, subprocess, sys, tempfile, time, html
from pathlib import Path
from staging_lifecycle import fetch, verify, LIMIT
from delivery import export
from testguide import bundle
from aggregate import parse
from directory import stable, build
from regional import MARKETS

SOURCE='starlite-tv'
URL='https://starlitetv.com/api/feeds/xmltv.xml?hours=72'
TERMS='https://starlitetv.com/developers'

CONDITIONAL={"us-epg-ut","epgshare-us","mjh-plutotv","mjh-plex","mjh-samsungtvplus"}
ALLOWED=CONDITIONAL|{SOURCE}

def eligible(sources):
    return [s for s in sources if (s['id']==SOURCE and s['url']==URL and s.get('enabled') and s.get('productionStatus')=='approved' and s.get('termsReference')==TERMS) or (s['id'] in CONDITIONAL and s.get('publicationEnabled') is True and s.get('productionStatus')=='conditional')]

def asset(root,d,read):
    n=d['file']
    if not re.fullmatch(r'[a-z0-9-]+\.json',n) or n=='manifest.json': raise ValueError('Unsafe asset name')
    raw=verify(read(n),d); (root/n).write_bytes(raw); return raw

def restore(root,read=fetch):
    root.mkdir(exist_ok=False)
    m=json.loads(read('manifest.json')); s=m['current']
    if m['schema']!=1: raise ValueError('Unsupported manifest')
    if s['sources']==['synthetic']: return None # deliberate one-time transition; never mix test data into live guide
    if not s['sources'] or not set(s['sources'])<=ALLOWED: raise ValueError('Unexpected source')
    for d in json.loads(asset(root,s['catalog'],read)).values(): asset(root,d,read)
    m['previous']=None; (root/'manifest.json').write_text(json.dumps(m)); return s

def make_data(path,source,now):
    schedules={}; _,metrics=parse(path,[],now,now+7*86400,{},source,schedules)
    entries=[]
    for item in metrics['discovered']:
        fid=item['feedId']; match=re.fullmatch(r'([a-z0-9-]+)\.starlite',fid)
        if not match: raise ValueError('Unexpected channel identity: '+fid)
        programs=schedules.get(stable(SOURCE,fid),[])
        if not any(p[0]<=now<p[1] for p in programs): print('Starlite missing current schedule:',fid)
        if not programs or max(p[1] for p in programs)<now+21600: print('Starlite insufficient future schedule:',fid)
        names=[n for n in item['names'] if not n.isdigit()]; name=names[0] if names else fid
        entries.append(dict(id=stable(SOURCE,fid),name=name,names=names,feedId=fid,source=SOURCE,platform='starlite',market='Streaming',country='US',category='FAST',geoKind='unverified',stationMarkets=[],providerEvidence=[dict(provider='starlite',status='official source')],links=[dict(provider='Starlite TV',url='https://starlitetv.com/#ch='+match[1])],programs=programs))
    if not entries or len(entries)!=metrics['inventoryCount'] or metrics['invalid']: raise ValueError('Incomplete or invalid feed')
    if not any(p[0]<=now<p[1] for e in entries for p in e['programs']): raise ValueError('No current programming: '+SOURCE)
    return dict(asOf=now,markets=MARKETS,providerScope=dict(selected=None,observedOnly=False,includeUnknown=False),providerLabels={'starlite':'Starlite TV'},entries=entries,consolidated=entries,register={'entries':[]},verified=False,marketCoverage={},attribution={'name':'Starlite TV','url':'https://starlitetv.com','terms':TERMS})

def validate(root,read=None):
    files=list(root.iterdir());
    if len(files)>20000 or any(not p.is_file() or p.stat().st_size>LIMIT for p in files): raise ValueError('Free asset limit exceeded')
    m=json.loads((root/'manifest.json').read_bytes()); read=read or (lambda n:(root/n).read_bytes())
    if m['schema']!=1 or not m['current']: raise ValueError('Invalid manifest')
    for s in (m['current'],m.get('previous')):
        if not s: continue
        if not s['sources'] or not set(s['sources'])<=ALLOWED or not s['activeFeeds']: raise ValueError('Unapproved snapshot')
        for d in json.loads(verify(read(s['catalog']['file']),s['catalog'])).values(): verify(read(d['file']),d)
    return m

def plex_catalog():
    """Fetch public lineup metadata only; never retain tokens or stream URLs."""
    import urllib.request, urllib.parse, uuid
    params={'X-Plex-Product':'UnityGuide','X-Plex-Version':'1.0','X-Plex-Client-Identifier':str(uuid.uuid4()),'X-Plex-Platform':'Web'}
    def request(url, extra=None, method='GET'):
        query=urllib.parse.urlencode({**params,**(extra or {})})
        req=urllib.request.Request(url+'?'+query,headers={'Accept':'application/json'},method=method)
        with urllib.request.urlopen(req,timeout=30) as response:
            return json.load(response)
    stage='anonymous authentication'
    try:
        token=request('https://clients.plex.tv/api/v2/users/anonymous',method='POST')['authToken']
        stage='genre discovery'
        root=request('https://epg.provider.plex.tv/')
        genres={g['identifier'] for f in root['MediaProvider']['Feature'] for g in f.get('GridChannelFilter',[]) if g.get('identifier')}
        matches={}
        for genre in sorted(genres):
            stage='channel lineup'
            data=request('https://epg.provider.plex.tv/lineups/plex/channels',{'genre':genre,'X-Plex-Token':token})
            for channel in data['MediaContainer'].get('Channel',[]):
                slug=channel.get('slug')
                if not isinstance(slug,str) or not re.fullmatch(r'[a-zA-Z0-9-]+',slug): continue
                for key in (channel.get('id'),channel.get('gridKey')):
                    if isinstance(key,str) and key:
                        matches.setdefault(key,set()).add(slug)
        # Plex lineup prefixes vary; the native station suffix can remain stable.
        suffixes={}
        for key,slugs in matches.items():
            if re.fullmatch(r'[a-f0-9]{24}-[a-f0-9]{24}',key):
                suffixes.setdefault(key.split('-')[1],set()).update(slugs)
        result={key:next(iter(slugs)) for key,slugs in matches.items() if len(slugs)==1}
        result.update({'station:'+key:next(iter(slugs)) for key,slugs in suffixes.items() if len(slugs)==1})
        print('Plex catalog identities:',len(result))
        return result
    except (OSError,ValueError,KeyError,TypeError) as exc:
        # Avoid logging request URLs or authentication tokens.
        print('Plex catalog unavailable at',stage,':',type(exc).__name__,getattr(exc,'code',''),'; retaining existing reviewed link rules')
        return {}

def collect(sources, paths, now, plex_links=None):
    schedules={}; stats=[]; official=None
    channels=json.loads(Path('channels.json').read_text())
    mappings=json.loads(Path('mappings.json').read_text())
    for source in sources:
        sid=source['id']
        if sid==SOURCE:
            official=make_data(paths[sid],source,now)
            continue
        _,m=parse(paths[sid],channels,now,now+48*3600,mappings.get(sid,{}),source,schedules)
        active=sum(x['current'] for x in m['variantCoverage'])
        if not active: raise ValueError('No current programming: '+sid)
        print(sid, 'current feeds:',active,'invalid records:',m['invalid'])
        stats.append(dict(m,id=sid,status='ok'))
    report={'sources':stats,'asOf':now}
    report['candidateDirectory'],report['verificationRegister']=build(report,channels,{})
    data=bundle(report,schedules,sources,plex_links=plex_links)
    # Do not expose the private review register in public assets.
    data['register']={'entries':[]}
    if official:
        for key in ('entries','consolidated'): data[key].extend(official[key])
    data['attribution']=[{'name':s['provider'],'url':s['website'],'status':s['productionStatus'],'upstream':s.get('upstreamGroup')} for s in sources]
    return data

def prepare(root):
    sources=eligible(json.loads(Path('sources.json').read_text()))
    if {s['id'] for s in sources}!=ALLOWED: raise ValueError('Publication source configuration incomplete')
    old=restore(root)
    with tempfile.TemporaryDirectory() as tmp:
        paths={}
        for source in sources:
            path=Path(tmp)/source['id']; paths[source['id']]=path
            subprocess.run(['curl','--fail','--silent','--show-error','--location','--max-redirs','3','--proto','=https','--proto-redir','=https','--max-time','120','--max-filesize',str(256*1024*1024),'--output',str(path),source['url']],check=True)
        data=collect(sources,paths,int(time.time()),plex_links=plex_catalog())
    active=sum(any(p[0]<=data['asOf']<p[1] for p in e['programs']) for e in data['entries'])
    if old:
        previous = old['activeFeeds']
        reduction = (previous - active) / max(previous, 1)

        print(f"Previous snapshot: {old['asOf']}")
        print(f"Candidate snapshot: {data['asOf']}")
        print(f"Previous active feeds: {previous}")
        print(f"Candidate active feeds: {active}")
        print(f"Coverage reduction: {reduction:.2%}")

        if data['asOf'] <= old['asOf']:
            raise ValueError('Candidate snapshot is not newer')

        if reduction > 0.10:
            raise ValueError('Coverage reduction exceeds 10%; retain existing publication')

    from location_registry import load_optional
    registry=load_optional(Path(__file__).with_name('location-registry.json'), MARKETS)
    if registry is not None: data['locationRegistry']=registry
    data['publicationIntervalSeconds']=21600
    result=export(root,data,{'sources':[{'id':s['id'],'status':'ok'} for s in sources]})
    if result['status']!='published-private': raise ValueError('Publication rejected')
    links=' · '.join('<a style="color:#8edac5" href="'+html.escape(url,quote=True)+'">'+html.escape(name)+'</a>' for name,url in sorted({(s['provider'],s['website']) for s in sources}))
    page=root/'index.html'; page.write_text(page.read_text().replace('Private EPG lab','Live programming staging').replace('<header>','<p>Schedule data: '+links+' · US-EPG upstream: EPGShare01. Conditional sources: public display rights not independently established.</p><header>',1),encoding='utf-8')
    (root/'_headers').write_text('/*\n  Access-Control-Allow-Origin: https://unityguide.dlgustafson1.workers.dev\n  X-Content-Type-Options: nosniff\n  Cache-Control: no-cache\n')
    validate(root); print('Publication ready:',active,'current feeds; sources:',len(sources))

def verify_publication(root, read=fetch, attempts=6, delay=30, sleep=time.sleep):
    expected=validate(root)
    def checked_read(name):
        try:
            return read(name)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise ValueError('Remote asset retrieval failed: '+name) from exc
    for attempt in range(attempts):
        try:
            if json.loads(checked_read('manifest.json'))!=expected:
                raise ValueError('Remote manifest differs')
            validate(root,checked_read)
            if json.loads(checked_read('manifest.json'))!=expected:
                raise ValueError('Remote manifest changed during verification')
            return expected
        except ValueError as exc:
            if attempt+1==attempts: raise
            print(f'Publication verification attempt {attempt+1} failed: {exc}; retrying',flush=True)
            sleep(delay)

if __name__=='__main__':
    root=Path('staging-assets')
    if sys.argv[1]=='prepare': prepare(root)
    elif sys.argv[1]=='verify':
        verify_publication(root)
        print('Published real programming verified')
    else: raise ValueError('Unknown mode')
