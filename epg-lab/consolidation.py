"""Conservative private-guide consolidation; explicit identity evidence only."""
import re
from collections import defaultdict
from directory import stable

def title_key(title):
    return re.sub(r'\s*\[NEW\]\s*$', '', title, flags=re.I).strip().casefold()

# Observed provider/channel identities, not inferred from similar names.
BUZZR={('epgtalk-free','113452.PlutoTV'),('epgtalk-free','93430.Plex'),('mjh-plutotv','5812bfbe4ced4f7b601b12e6')}
FARSCAPE={('epgtalk-free','130175.Plex'),('mjh-plex','6a1610bebdf296985fd95603-635195e9ccee3e1547a8831a')}
LINKS={('plex','buzzr'):'https://watch.plex.tv/live-tv/channel/buzzr',('plex','stargate by mgm'):'https://watch.plex.tv/live-tv/channel/stargate-by-mgm'}

# Reviewed identity candidates, not proof of provider availability.
BUZZR.update({('epgtalk-local','I32.3.108536.gracenote.com'),('epgtalk-free','113452.SamsungTVPlus'),('epgtalk-free','113452.Tubi'),('us-epg-ut','BUZZR.Stream.us2'),('mjh-samsungtvplus','USBD700021WG')})

BUZZR.add(("mjh-plex","6a1610bebdf296985fd95603-66a2d71b0b91165254efdb40"))

def compatible(a,b):
    # Compare only shared coverage; require three matching slots for new associations.
    if not a or not b: return False
    lo=max(a[0][0],b[0][0]); hi=min(max(p[1] for p in a),max(p[1] for p in b))
    aa=[p for p in a if p[0]<hi and p[1]>lo]; bb=[p for p in b if p[0]<hi and p[1]>lo]
    return len(aa)>=3 and [(p[0],p[1],title_key(p[2])) for p in aa]==[(p[0],p[1],title_key(p[2])) for p in bb]

def candidate_key(e):
    # Preserve geographic, language and resolution qualifiers; strip provider suffix only.
    name=re.sub(r"\s*\((?:plex|pluto(?: tv)?|tubi|samsung(?: tv plus)?|roku)\)\s*$", "", e.get("name", ""), flags=re.I)
    return (name.strip().casefold(), tuple(sorted(e.get("resolutions", []))), tuple(sorted(e.get("feedLabels", []))))

def schedule_agrees(a,b):
    if not compatible(a,b): return False
    by_slot={(p[0],p[1]):p for p in b}
    for p in a:
        q=by_slot.get((p[0],p[1]))
        if not q: continue
        x=p[3] if len(p)>3 else {}; y=q[3] if len(q)>3 else {}
        if x.get('episode') and y.get('episode') and x['episode'].strip().casefold()!=y['episode'].strip().casefold(): return False
        # Compare identifiers only when their declared numbering systems agree.
        xx={v.get('system'):v.get('value') for v in x.get('episodeNumbers',[]) if v.get('system') in ('xmltv_ns','dd_progid')}
        yy={v.get('system'):v.get('value') for v in y.get('episodeNumbers',[]) if v.get('system') in ('xmltv_ns','dd_progid')}
        if any(xx[k] and yy[k] and xx[k]!=yy[k] for k in xx.keys() & yy.keys()): return False
    return True

def consolidate(entries, combine=True, now=None):
    reviewed=defaultdict(list); candidates=defaultdict(list); output=[]
    for original in entries:
        e=dict(original); identity=(e['source'],e.get('feedId')); name=e.get('name',''); platform=e.get('platform')
        key='BUZZR' if identity in BUZZR else 'Farscape' if identity in FARSCAPE else None
        e['links']=[]
        clean=re.sub(r'\s*\(plex\)$','',name,flags=re.I).casefold()
        if identity in BUZZR and (platform,clean)==('plex','buzzr'): e['links']=[{'provider':platform,'url':LINKS[platform,clean]}]
        # Native Pluto identifiers are provider-specific, unlike third-party numeric IDs.
        if platform=='pluto' and identity[0]=='mjh-plutotv' and re.fullmatch(r'[a-f0-9]{24}',identity[1] or ''):
            e['links']=[{'provider':'pluto','url':'https://pluto.tv/us/live-tv/'+identity[1],'availability':'unverified'}]
        elif platform=='pluto' and identity==('epgtalk-free','113452.PlutoTV'):
            e['links']=[{'provider':'pluto','url':'https://pluto.tv/us/live-tv/5812bfbe4ced4f7b601b12e6','availability':'unverified'}]
        if identity in FARSCAPE and (platform,clean)==('plex','farscape'):
            e['links']=[{'provider':'plex','url':'https://watch.plex.tv/live-tv/channel/farscape'}]
        if identity[0]=='starlite-tv' and re.fullmatch(r'[a-z0-9-]+\.starlite',identity[1] or ''):
            e['links']=[{'provider':'starlite','url':'https://starlitetv.com/#ch='+identity[1].removesuffix('.starlite')}]
        if not combine: output.append(e); continue
        if key: reviewed[key].append(e)
        else: candidates[candidate_key(e)].append(e)
    def row(name,feeds,kind):
        base=max(feeds,key=lambda e:(any(p[0]<=now<p[1] for p in e['programs']) if now is not None else bool(e['programs']),len(e['programs']),e['id']))
        links={l['provider']:l for e in feeds if e is base or schedule_agrees(base['programs'],e['programs']) for l in e['links']}
        return {**base,'id':stable('consolidated',kind,name,sorted(e['id'] for e in feeds)),'defaultVariant':base['id'],'name':name,'names':sorted({name}|{n for e in feeds for n in e.get('names',[])}),'links':list(links.values()),'members':[e['id'] for e in feeds],'platforms':sorted({e['platform'] for e in feeds if e.get('platform')}),'groupKind':kind,'variants':[{**e,'agrees':e is base or schedule_agrees(base['programs'],e['programs']),'alternativeLinks':list({l['provider']:l for f in feeds if f is not e and schedule_agrees(e['programs'],f['programs']) for l in f['links']}.values())} for e in feeds]}
    # Shared upstream identifier requires corroborating schedule and feed metadata.
    for key, feeds in list(candidates.items()):
        remaining=[]
        for e in feeds:
            if (e['source'],e.get('feedId'))==('epgshare-us','BUZZR.Stream.us2') and any(
                tuple(sorted(e.get('resolutions',[])))==tuple(sorted(f.get('resolutions',[])))
                and tuple(sorted(e.get('feedLabels',[])))==tuple(sorted(f.get('feedLabels',[])))
                and schedule_agrees(e['programs'],f['programs'])
                for f in reviewed.get('BUZZR',[]) if (f['source'],f.get('feedId'))==('us-epg-ut','BUZZR.Stream.us2')):
                reviewed['BUZZR'].append(e)
            else: remaining.append(e)
        candidates[key]=remaining
    for name,feeds in reviewed.items(): output.append(row(name,feeds,'reviewed identity'))
    for key,feeds in candidates.items():
        clusters=[]
        # Complete-link grouping prevents transitive matches from hiding conflicts.
        # Bound comparisons for pathological generic names; leave excess candidates separate.
        if not key[0] or len(feeds)>40: output.extend(feeds); continue
        for e in sorted(feeds,key=lambda e:(-len(e['programs']),e['id'])):
            for group in clusters:
                if all(schedule_agrees(e['programs'],f['programs']) for f in group): group.append(e); break
            else: clusters.append([e])
        for group in clusters:
            output.append(row(re.sub(r'\s*\((?:plex|pluto(?: tv)?|tubi|samsung(?: tv plus)?|roku)\)\s*$', '', group[0]['name'], flags=re.I),group,'observed schedule candidate') if len(group)>1 else group[0])
    return output

def metrics(entries,rows):
    return {'originalFeeds':len(entries),'consolidatedRows':len(rows),'rowsRemoved':len(entries)-len(rows),'reviewedGroups':sum(r.get('groupKind')=='reviewed identity' for r in rows),'automaticGroups':sum(r.get('groupKind')=='observed schedule candidate' for r in rows)}
