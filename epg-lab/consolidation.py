"""Conservative private-guide consolidation; explicit identity evidence only."""
import re

def title_key(title):
    return re.sub(r'\s*\[NEW\]\s*$', '', title, flags=re.I).strip().casefold()

# Observed provider/channel identities, not inferred from similar names.
BUZZR={('epgtalk-free','113452.PlutoTV'),('epgtalk-free','93430.Plex'),('mjh-plutotv','5812bfbe4ced4f7b601b12e6')}
FARSCAPE={('epgtalk-free','130175.Plex'),('mjh-plex','6a1610bebdf296985fd95603-635195e9ccee3e1547a8831a')}
LINKS={('plex','buzzr'):'https://watch.plex.tv/live-tv/channel/buzzr',('plex','stargate by mgm'):'https://watch.plex.tv/live-tv/channel/stargate-by-mgm'}

def consolidate(entries, combine=True):
    groups={}; output=[]
    for e in entries:
        e=dict(e); identity=(e['source'],e.get('feedId'))
        name=e.get('name',''); platform=e.get('platform')
        key='BUZZR' if identity in BUZZR else 'Farscape' if identity in FARSCAPE else None
        e['links']=[]
        clean=re.sub(r'\s*\(plex\)$','',name,flags=re.I).casefold()
        if (platform,clean) in LINKS: e['links']=[{'provider':platform,'url':LINKS[platform,clean]}]
        if not key or not combine: output.append(e); continue
        groups.setdefault(key,[]).append(e)
    for name, feeds in groups.items():
        # Merge only when every overlapping interval agrees; no gap filling across conflicting feeds.
        base=max(feeds,key=lambda e:len(e['programs'])); merged={tuple(p[:2]):list(p) for p in base['programs']}; safe=True
        for e in feeds:
            for p in e['programs']:
                overlaps=[q for q in merged.values() if p[0]<q[1] and p[1]>q[0]]
                if overlaps:
                    q=merged.get(tuple(p[:2]));
                    if q is None or title_key(q[2])!=title_key(p[2]): safe=False; break
                    if len(p)>3 and p[3] and (len(q)<4 or not q[3]): q[3:]=p[3:]
                else: merged[tuple(p[:2])]=list(p)
            if not safe: break
        if not safe: output.extend(feeds); continue
        links={l['url']:l for e in feeds for l in e['links']}
        output.append({**base,'name':name,'names':sorted({n for e in feeds for n in e.get('names',[])}),'programs':sorted(merged.values()),'links':list(links.values()),'members':[e['id'] for e in feeds],'platforms':sorted({e['platform'] for e in feeds if e.get('platform')})})
    return output
