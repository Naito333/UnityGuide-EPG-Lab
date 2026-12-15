import hashlib, difflib, argparse, collections, datetime as dt, gzip, json, re, tempfile, time, urllib.request, xml.etree.ElementTree as ET
try:
    import resource
except ImportError:
    resource = None
from pathlib import Path
from directory import build, stable
from testguide import bundle, write_guide
from providers import PROVIDERS
from delivery import export
UTC=dt.timezone.utc

def norm(s): return re.sub(r'\s+', ' ', s.strip()).casefold()
from consolidation import title_key
def stamp(s):
    return int(dt.datetime.strptime(s.strip(), '%Y%m%d%H%M%S %z').timestamp())
def attributes(names):
    text=' '.join(names)
    quality=set(re.findall(r'(?<![a-z0-9])(?:SD|HD|FHD|UHD|4K|720P|1080P|2160P)(?![a-z0-9])',text.upper()))
    region=set(re.findall(r'\b(?:East|West|Eastern|Pacific)\b',text,re.I))
    return dict(resolutions=sorted(quality),feedLabels=sorted(x.casefold() for x in region))

def compare_schedules(a,b):
    # Exact interval/title equality only, within the observed shared time window.
    if not a or not b: return dict(status='insufficient_data',compared=0)
    start=max(min(x[0] for x in a),min(x[0] for x in b)); stop=min(max(x[1] for x in a),max(x[1] for x in b))
    aa={(x,y,norm(t)) for x,y,t in a if x>=start and y<=stop}; bb={(x,y,norm(t)) for x,y,t in b if x>=start and y<=stop}
    n=len(aa|bb); same=len(aa&bb)
    return dict(status=('observed_equivalent' if n>=3 and aa==bb else 'different' if n>=3 else 'insufficient_data'),compared=n,identical=same,windowStart=start,windowStop=stop)

# Provider identity is not inferred from a shared programme or generic alias.
PLATFORMS={'pluto':'pluto','plutotv':'pluto','plex':'plex','samsungtvplus':'samsung','tubi':'tubi','roku':'roku','prime':'prime','peacock':'peacock','paramount+':'paramount+','espn+':'espn+'}
SOURCE_PLATFORMS={'mjh-plutotv':'pluto','mjh-plex':'plex','mjh-samsungtvplus':'samsung','starlite-tv':'starlite'}
def platform_key(value):
    return PLATFORMS.get(re.sub(r'[^a-z0-9+]','',norm(value)))
def feed_platform(source,fid,names):
    found=set()
    if source.get('id') in SOURCE_PLATFORMS: found.add(SOURCE_PLATFORMS[source['id']])
    suffix=platform_key(fid.rsplit('.',1)[-1]) if '.' in fid else None
    if suffix: found.add(suffix)
    for name in names:
        m=re.search(r'\(([^()]*)\)\s*$',name)
        if m and platform_key(m[1]): found.add(platform_key(m[1]))
    if len(found)>1: return 'ambiguous'
    return next(iter(found), 'unknown-fast' if source.get('id')=='epgtalk-free' else None)
def target_platform(channel):
    return PLATFORMS.get(norm(channel.get('name','')).split(' ')[0])

def parse(path, channels, now, end, reviewed=None, source=None, private_schedules=None):
    reviewed=reviewed or {}
    source=source or {}
    reviewed_targets=set(reviewed.values())
    shared=[]; blocked=[]; targets={c["id"]:c for c in channels}
    aliases=collections.defaultdict(set)
    for c in channels:
        for a in c['aliases']: aliases[norm(a)].add(c['id'])
    inventory={}; mapping={}; variants=collections.defaultdict(set); private_meta={}; records=collections.defaultdict(set); ambiguous=0; invalid=0
    with open(path,'rb') as raw:
        stream=gzip.GzipFile(fileobj=raw) if raw.read(2)==b'\x1f\x8b' else raw
        raw.seek(0)
        # Bound decompressed input, including gzip bombs.
        class Bounded:
            count=0
            def read(self,n):
                b=stream.read(n); self.count+=len(b)
                if self.count>1024**3: raise ValueError('decompressed size limit')
                return b
        parser=ET.iterparse(Bounded(),events=('start','end')); _,root=next(parser)
        for event,e in parser:
            if event!='end': continue
            if e.tag=='channel':
                ids=set()
                names=[e.get('id','')]+[x.text or '' for x in e.findall('display-name')]
                for name in names: ids.update(aliases.get(norm(name),set()))
                fid=e.get('id',''); platform=feed_platform(source,fid,names[1:])
                inventory[fid]=dict(names=names[1:],matches=sorted(ids),platform=platform,**attributes(names))
                if fid in reviewed: ids={reviewed[fid]}
                # A provider-qualified target requires a matching provider and an exact
                # qualified alias. Generic FAST names remain discovery candidates.
                allowed={cid for cid in ids if platform not in ('ambiguous','unknown-fast') and target_platform(targets[cid])==platform}
                if source.get('id')=='epgtalk-local':
                    allowed={cid for cid in allowed if cid.startswith('local-')}
                if ids-allowed: blocked.append(dict(feedId=fid,platform=platform,targetIds=sorted(ids-allowed)))
                ids=allowed
                if len(ids)==1: mapping[e.get('id')]=next(iter(ids))
                elif len(ids)>1: ambiguous+=1
                root.remove(e)
            elif e.tag=='programme':
                fid=e.get('channel'); cid=mapping.get(fid)
                if fid in inventory:
                    try:
                        a,b=stamp(e.attrib['start']),stamp(e.attrib['stop']); title=(e.findtext('title') or '').strip()
                        if not title or not 0<b-a<=86400: raise ValueError('invalid interval')
                        if a<end and b>now:
                            variants[fid].add((a,b,title))
                            if private_schedules is not None:
                                private_meta[(fid,a,b,title)]={k:v for k,v in {"episode":e.findtext("sub-title"),"episodeNumber":e.findtext("episode-num"),"episodeNumbers":[{"system":x.get("system",""),"value":x.text} for x in e.findall("episode-num")],"new":True if e.find("new") is not None else None}.items() if v is not None}
                            if cid: records[cid].add((a,b,title))
                    except (ValueError,KeyError): invalid+=1
                root.remove(e)
    # Multiple upstream channel IDs for one target may represent different feeds.
    # Quarantine rather than silently combining their schedules.
    counts=collections.Counter(mapping.values())
    collisions=sorted(k for k,v in counts.items() if v>1)
    for k in collisions:
        records.pop(k,None)
        fids=sorted(fid for fid,target in mapping.items() if target==k)
        # Share only identical complete observed record sets, not partial windows.
        first=variants[fids[0]]
        if len(first)>=3 and all(variants[fid]==first for fid in fids[1:]):
            records[k]=set(first)
            shared.append(dict(id=k,feedIds=fids,programCount=len(first)))
    matched_ids=(set(mapping.values())-set(collisions))|{x['id'] for x in shared}
    def diagnostic_key(value):
        value=norm(value)
        value=re.sub(r'\.us$', '', value)
        value=re.sub(r'\s+hd$', '', value)
        return re.sub(r'[^a-z0-9]', '', value)
    index=collections.defaultdict(list)
    for fid,info in inventory.items():
        for name in [fid]+info['names']:
            key=diagnostic_key(name)
            if key: index[key].append(fid)
    missing=[]
    for c in channels:
        if c['id'] in matched_ids: continue
        keys={diagnostic_key(a) for a in c['aliases']}
        candidates=set()
        for key in keys:
            candidates.update(index.get(key,[]))
            if len(key)>=4:
                for close in difflib.get_close_matches(key,index.keys(),n=4,cutoff=.85): candidates.update(index[close])
        missing.append(dict(id=c['id'],name=c['name'],candidates=[dict(feedId=fid,names=inventory[fid]['names']) for fid in sorted(candidates)[:8]]))
    comparisons=[]
    for c in channels:
        exact={fid for fid,target in mapping.items() if target==c['id']}
        related=set(exact)
        for alias in c['aliases']: related.update(index.get(diagnostic_key(alias),[]))
        if len(related)<2: continue
        # Candidate comparisons are diagnostic only; never merge variant identities.
        from itertools import combinations
        pairs=list(combinations(sorted(related)[:12],2))
        comparisons.append(dict(id=c['id'],candidateCount=len(related),truncated=len(related)>12,pairs=[dict(left=a,right=b,**compare_schedules(variants[a],variants[b])) for a,b in pairs]))
    discovered=[]
    for fid, info in sorted(inventory.items()):
        if fid in mapping: continue
        items=variants[fid]
        discovered.append(dict(id="discovered-"+hashlib.sha256((source.get("id", "")+"\0"+fid).encode()).hexdigest()[:24],feedId=fid,names=info["names"],resolutions=info["resolutions"],feedLabels=info["feedLabels"],country=source.get("country","US"),provider=source.get("provider"),distributionPlatform=info["platform"],candidateTargetIds=info["matches"],programCount=len(items),current=any(a<=now<b for a,b,_ in items),reviewRequired=True))
    if private_schedules is not None:
        for fid, items in variants.items():
            if items: private_schedules[stable(source.get("id", ""),fid)]= [(*p,private_meta.get((fid,*p),{})) for p in sorted(items)]
    variant_coverage=[dict(feedId=fid,programCount=len(items),current=any(a<=now<b for a,b,_ in items)) for fid,items in sorted(variants.items())]
    return records,dict(blockedAssociations=blocked,discovered=discovered,sharedSchedules=shared,variantComparisons=comparisons,variantCoverage=variant_coverage,inventoryCount=len(inventory),inventory=[dict(feedId=k,**v) for k,v in sorted(inventory.items())],unmatched=missing,collisions=collisions,matchedIds=sorted(matched_ids),matched=len(matched_ids),ambiguous=ambiguous,invalid=invalid)

def merge(results, diagnostics=None, now=None):
    merged=collections.defaultdict(list); conflicts=0
    counts=collections.Counter(); details=[]; affected=set(); pairs=collections.Counter()
    def record(p):
        return {k:p[k] for k in ("startUtc","stopUtc","sources")}
    for source,records in sorted(results,key=lambda x:(-x[0]['priority'],x[0]['id'])):
        for cid,items in records.items():
            for a,b,title in sorted(items):
                overlaps=[p for p in merged[cid] if a<p['stopUtc'] and b>p['startUtc']]
                if overlaps:
                    exact=[p for p in overlaps if (a,b,title_key(title))==(p['startUtc'],p['stopUtc'],title_key(p['title']))]
                    if not exact:
                        conflicts+=1; affected.add(cid)
                        kinds=[]; competing=[]
                        for p in overlaps:
                            same=title_key(title)==title_key(p['title'])
                            kind=('same_title_different_interval' if same else 'different_title_same_interval' if (a,b)==(p['startUtc'],p['stopUtc']) else 'different_title_overlapping_interval')
                            kinds.append(kind)
                            competing.append(dict(**record(p),classification=kind))
                            for other in p['sources']: pairs[tuple(sorted((source['id'],other)))]+=1
                        kind=kinds[0] if len(set(kinds))==1 else 'mixed_overlap'
                        counts[kind]+=1
                        details.append(dict(channelId=cid,classification=kind,incoming=dict(startUtc=a,stopUtc=b,sources=[source['id']]),competing=competing,current=now is not None and a<=now<b,decision='priority_retained_unverified'))
                    else:
                        counts["identical_records"]+=1
                        for p in exact:
                            if source['id'] not in p['sources']: p['sources'].append(source['id'])
                    continue
                merged[cid].append(dict(startUtc=a,stopUtc=b,title=title,source=source['id'],sources=[source['id']]))
    if diagnostics is not None:
        diagnostics.update(counts=dict(counts),affectedChannels=sorted(affected),sourcePairs=[dict(sources=list(k),overlaps=v) for k,v in sorted(pairs.items())],details=details,unresolved=conflicts)
    return {k:sorted(v,key=lambda p:p['startUtc']) for k,v in merged.items()},conflicts

def source_document(sources):
    lines=['# EPG sources','', 'Development registry, not a list of production integrations. Original XMLTV files are not published. Permission status is not a legal determination.','']
    for s in sources:
        lines.extend([f"## {s['id']}",f"- Provider: {s['provider']}",f"- Public feed: {s['url']}",f"- Website: {s['website']}",f"- Coverage: {s['coverage']}",f"- Validation: {'enabled' if s['enabled'] else 'disabled'}",f"- Production: {s['productionStatus']}",f"- Terms reference: {s['termsReference']}",f"- Permission notes: {s['permissionNotes']}",f"- Review status: {s['reviewStatus']}",'- Retrieval: manual validation only; proposed production interval six hours, subject to source terms.',''])
    return '\n'.join(lines)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--sources',default='sources.json'); p.add_argument('--channels',default='channels.json'); p.add_argument('--out',default='report.json'); p.add_argument('--local',action='append',default=[],help='source-id=local XMLTV path'); p.add_argument('--schedule',help='optional PRIVATE local output; do not publish without permission'); p.add_argument('--document',default='EPG-SOURCES.md'); p.add_argument('--now',type=int,default=int(time.time())); p.add_argument('--register',default='verification-register.json'); p.add_argument('--private-guide',help='generate local HTML; never publish without permission'); p.add_argument('--guide-market',help='limit private guide to selected market plus nonlocal candidates'); p.add_argument("--guide-provider",action="append",choices=sorted(PROVIDERS),help="repeat for each provider candidate"); p.add_argument("--observed-only",action="store_true"); p.add_argument("--include-unknown",action="store_true"); p.add_argument("--private-delivery",help="private local snapshot directory"); args=p.parse_args(); private_schedules={} if args.private_guide or args.private_delivery else None
    sources=json.loads(Path(args.sources).read_text()); channels=json.loads(Path(args.channels).read_text()); local=dict(x.split('=',1) for x in args.local); results=[]; stats=[]; t=time.monotonic()
    Path(args.document).write_text(source_document(sources),encoding="utf-8")
    for s in sources:
        if not s.get('enabled') or (local and s['id'] not in local):
            stats.append(dict(id=s['id'],status='skipped',reason='disabled' if not s.get('enabled') else 'not selected by --local')); continue
        start=time.monotonic(); row={'id':s['id']}
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(local[s['id']]) if s['id'] in local else Path(tmp)/'feed'
                if s['id'] not in local:
                    req=urllib.request.Request(s['url'],headers={'User-Agent':'UnityGuide-EPG-validation/0.1'})
                    with urllib.request.urlopen(req,timeout=30) as r, path.open('wb') as f:
                        total=0
                        while chunk:=r.read(65536):
                            total+=len(chunk)
                            if total>256*1024**2 or time.monotonic()-start>180: raise ValueError('download limit')
                            f.write(chunk)
                reviewed=json.loads(Path('mappings.json').read_text()).get(s['id'],{}) if Path('mappings.json').exists() else {}
                if not set(reviewed.values()) <= {c['id'] for c in channels}: raise ValueError('unknown mapping target')
                records,metrics=parse(path,channels,args.now,args.now+7*86400,reviewed,s,private_schedules); results.append((s,records)); row.update(metrics,bytes=path.stat().st_size,programs=sum(map(len,records.values())),current=sum(any(a<=args.now<b for a,b,_ in v) for v in records.values()),status='ok')
        except Exception as e: row.update(status='error',error=str(e))
        row['seconds']=round(time.monotonic()-start,2); stats.append(row)
    diagnostics={}; merged,conflicts=merge(results,diagnostics,args.now); current={k for k,v in merged.items() if any(p['startUtc']<=args.now<p['stopUtc'] for p in v)}; payload=json.dumps(merged,separators=(',',':')).encode(); report=dict(asOf=args.now,channels=len(channels),matchedWithPrograms=len(merged),current=len(current),missingCurrent=[c['name'] for c in channels if c['id'] not in current],conflicts=conflicts,sources=stats,outputBytes=len(payload),gzipBytes=len(gzip.compress(payload)),seconds=round(time.monotonic()-t,2),peakRSSKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None)
    report["conflictAnalysis"]=diagnostics
    report['identityReview']={'blockedAssociations':sum(len(r.get('blockedAssociations',[])) for r in stats),'candidateFeedsWithCurrent':sum(sum(x['current'] for x in r.get('discovered',[])) for r in stats),'candidateFeedsAreNotVerifiedChannels':True}
    # Compare source coverage in priority order, without counting duplicates twice.
    seen=set()
    for source,records in sorted(results,key=lambda x:(-x[0]['priority'],x[0]['id'])):
        active={k for k,v in records.items() if any(a<=args.now<b for a,b,_ in v)}
        row=next(r for r in stats if r['id']==source['id'])
        row['additionalCurrent']=len(active-seen); seen.update(active)
        row['discoveredCurrent']=sum(x['current'] for x in row['discovered'])
        row['latestStopUtc']=max((b for items in records.values() for a,b,t in items),default=None)
    def category(c):
        if c['id'].startswith('local-'): return 'local'
        if c['name'].startswith(('Pluto ', 'Tubi ', 'Roku ', 'Prime ', 'Peacock ', 'Paramount+ ', 'ESPN+ ')): return 'streaming'
        if c['id'].startswith('nat-'): return 'national'
        return 'streaming'
    report['categories']={}
    for c in channels:
        row=report['categories'].setdefault(category(c),dict(total=0,current=0,withPrograms=0))
        row['total']+=1; row['current']+=c['id'] in current; row['withPrograms']+=c['id'] in merged
    report['duplicateDisplayNames']=[dict(name=name,ids=ids) for name,ids in sorted(collections.defaultdict(list, {name:[c['id'] for c in channels if c['name']==name] for name in {c['name'] for c in channels}}).items()) if len(ids)>1]
    report['missingCurrentIds']=[c['id'] for c in channels if c['id'] not in current]
    if not results: report['error']='No source processed successfully; inspect source statuses.'
    register=Path(args.register)
    previous=json.loads(register.read_text()) if register.exists() else {}
    report['candidateDirectory'],report['verificationRegister']=build(report,channels,previous)
    register.write_text(json.dumps(report['verificationRegister'],indent=2))
    if args.private_guide or args.private_delivery:
        data=bundle(report,private_schedules,sources,market=args.guide_market,providers=set(args.guide_provider) if args.guide_provider else None,observed_only=args.observed_only,include_unknown=args.include_unknown)
        if args.private_guide: report["privateGuideMetrics"]=write_guide(args.private_guide,data)
        if args.private_delivery: report["deliveryMetrics"]=export(args.private_delivery,data,report)
    Path(args.out).write_text(json.dumps(report,indent=2)); print(json.dumps({**{k:v for k,v in report.items() if k not in ("candidateDirectory","verificationRegister")},"conflictAnalysis":{k:v for k,v in diagnostics.items() if k!="details"},"sources":[{k:v for k,v in r.items() if k not in ("inventory","unmatched","matchedIds","variantComparisons","variantCoverage","discovered")} for r in stats]},indent=2))
    if args.schedule and merged: Path(args.schedule).write_bytes(payload)
    return 0 if merged else 1
if __name__=='__main__': raise SystemExit(main())
