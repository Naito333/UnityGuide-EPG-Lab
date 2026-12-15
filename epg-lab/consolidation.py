"""Conservative private-guide consolidation; explicit identity evidence only."""
import re

def title_key(title):
    return re.sub(r'\s*\[NEW\]\s*$', '', title, flags=re.I).strip().casefold()

# Observed provider/channel identities, not inferred from similar names.
BUZZR={('epgtalk-free','113452.PlutoTV'),('epgtalk-free','93430.Plex'),('mjh-plutotv','5812bfbe4ced4f7b601b12e6')}
FARSCAPE={('epgtalk-free','130175.Plex'),('mjh-plex','6a1610bebdf296985fd95603-635195e9ccee3e1547a8831a')}
LINKS={('plex','buzzr'):'https://watch.plex.tv/live-tv/channel/buzzr',('plex','stargate by mgm'):'https://watch.plex.tv/live-tv/channel/stargate-by-mgm'}

# Reviewed identity candidates, not proof of provider availability.
BUZZR.update({('epgtalk-local','I32.3.108536.gracenote.com'),('epgtalk-free','113452.SamsungTVPlus'),('epgtalk-free','113452.Tubi'),('us-epg-ut','BUZZR.Stream.us2'),('mjh-samsungtvplus','USBD700021WG')})

def compatible(a,b):
    # Compare only shared coverage; require three matching slots for new associations.
    if not a or not b: return False
    lo=max(a[0][0],b[0][0]); hi=min(max(p[1] for p in a),max(p[1] for p in b))
    aa=[p for p in a if p[0]<hi and p[1]>lo]; bb=[p for p in b if p[0]<hi and p[1]>lo]
    return len(aa)>=3 and [(p[0],p[1],title_key(p[2])) for p in aa]==[(p[0],p[1],title_key(p[2])) for p in bb]

def consolidate(entries, combine=True, now=None):
    groups={}; output=[]
    for original in entries:
        e=dict(original); identity=(e['source'],e.get('feedId')); name=e.get('name',''); platform=e.get('platform')
        key='BUZZR' if identity in BUZZR else 'Farscape' if identity in FARSCAPE else None
        e['links']=[]
        clean=re.sub(r'\s*\(plex\)$','',name,flags=re.I).casefold()
        if (platform,clean) in LINKS: e['links']=[{'provider':platform,'url':LINKS[platform,clean]}]
        if not key or not combine: output.append(e); continue
        groups.setdefault(key,[]).append(e)
    for name, feeds in groups.items():
        # One reviewed identity row; retain every independent schedule, including conflicts.
        base=max(feeds,key=lambda e: (any(p[0]<=now<p[1] for p in e['programs']) if now is not None else bool(e['programs']),len(e['programs'])))
        links={l['url']:l for e in feeds for l in e['links']}
        output.append({**base,'name':name,'names':sorted({name}|{n for e in feeds for n in e.get('names',[])}),'links':list(links.values()),'members':[e['id'] for e in feeds],'platforms':sorted({e['platform'] for e in feeds if e.get('platform')}),'variants':[{**e,'agrees':e is base or compatible(base['programs'],e['programs'])} for e in feeds]})
    return output
