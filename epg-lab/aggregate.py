import difflib, argparse, collections, datetime as dt, gzip, json, re, tempfile, time, urllib.request, xml.etree.ElementTree as ET, resource
from pathlib import Path
UTC=dt.timezone.utc

def norm(s): return re.sub(r'\s+', ' ', s.strip()).casefold()
def stamp(s):
    return int(dt.datetime.strptime(s.strip(), '%Y%m%d%H%M%S %z').timestamp())
def parse(path, channels, now, end):
    aliases=collections.defaultdict(set)
    for c in channels:
        for a in c['aliases']: aliases[norm(a)].add(c['id'])
    inventory={}; mapping={}; records=collections.defaultdict(set); ambiguous=0; invalid=0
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
                inventory[e.get('id','')]=dict(names=names[1:],matches=sorted(ids))
                if len(ids)==1: mapping[e.get('id')]=next(iter(ids))
                elif len(ids)>1: ambiguous+=1
                root.remove(e)
            elif e.tag=='programme':
                cid=mapping.get(e.get('channel'))
                if cid:
                    try:
                        a,b=stamp(e.attrib['start']),stamp(e.attrib['stop']); title=(e.findtext('title') or '').strip()
                        if not title or not 0<b-a<=86400: raise ValueError('invalid interval')
                        if a<end and b>now: records[cid].add((a,b,title))
                    except (ValueError,KeyError): invalid+=1
                root.remove(e)
    # Multiple upstream channel IDs for one target may represent different feeds.
    # Quarantine rather than silently combining their schedules.
    counts=collections.Counter(mapping.values())
    collisions=sorted(k for k,v in counts.items() if v>1)
    for k in collisions: records.pop(k,None)
    matched_ids=set(mapping.values())-set(collisions)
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
    return records,dict(inventoryCount=len(inventory),inventory=[dict(feedId=k,**v) for k,v in sorted(inventory.items())],unmatched=missing,collisions=collisions,matchedIds=sorted(matched_ids),matched=len(matched_ids),ambiguous=ambiguous,invalid=invalid)

def merge(results):
    merged=collections.defaultdict(list); conflicts=0
    for source,records in sorted(results,key=lambda x:(-x[0]['priority'],x[0]['id'])):
        for cid,items in records.items():
            for a,b,title in sorted(items):
                overlaps=[p for p in merged[cid] if a<p['stopUtc'] and b>p['startUtc']]
                if overlaps:
                    if not any((a,b,norm(title))==(p['startUtc'],p['stopUtc'],norm(p['title'])) for p in overlaps): conflicts+=1
                    continue
                merged[cid].append(dict(startUtc=a,stopUtc=b,title=title,source=source['id']))
    return {k:sorted(v,key=lambda p:p['startUtc']) for k,v in merged.items()},conflicts

def main():
    p=argparse.ArgumentParser(); p.add_argument('--sources',default='sources.json'); p.add_argument('--channels',default='channels.json'); p.add_argument('--out',default='report.json'); p.add_argument('--local',action='append',default=[],help='source-id=local XMLTV path'); p.add_argument('--schedule',help='optional PRIVATE local output; do not publish without permission'); p.add_argument('--now',type=int,default=int(time.time())); args=p.parse_args()
    sources=json.loads(Path(args.sources).read_text()); channels=json.loads(Path(args.channels).read_text()); local=dict(x.split('=',1) for x in args.local); results=[]; stats=[]; t=time.monotonic()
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
                records,metrics=parse(path,channels,args.now,args.now+7*86400); results.append((s,records)); row.update(metrics,bytes=path.stat().st_size,programs=sum(map(len,records.values())),current=sum(any(a<=args.now<b for a,b,_ in v) for v in records.values()),status='ok')
        except Exception as e: row.update(status='error',error=str(e))
        row['seconds']=round(time.monotonic()-start,2); stats.append(row)
    merged,conflicts=merge(results); current={k for k,v in merged.items() if any(p['startUtc']<=args.now<p['stopUtc'] for p in v)}; payload=json.dumps(merged,separators=(',',':')).encode(); report=dict(asOf=args.now,channels=len(channels),matchedWithPrograms=len(merged),current=len(current),missingCurrent=[c['name'] for c in channels if c['id'] not in current],conflicts=conflicts,sources=stats,outputBytes=len(payload),gzipBytes=len(gzip.compress(payload)),seconds=round(time.monotonic()-t,2),peakRSSKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    # Compare source coverage in priority order, without counting duplicates twice.
    seen=set()
    for source,records in sorted(results,key=lambda x:(-x[0]['priority'],x[0]['id'])):
        active={k for k,v in records.items() if any(a<=args.now<b for a,b,_ in v)}
        row=next(r for r in stats if r['id']==source['id'])
        row['additionalCurrent']=len(active-seen); seen.update(active)
    def category(c):
        if c['id'].startswith('local-'): return 'local'
        if c['name'].startswith(('Pluto ', 'Tubi ', 'Roku ', 'Prime ', 'Peacock ', 'Paramount+ ', 'ESPN+ ')): return 'streaming'
        if c['id'].startswith('nat-'): return 'national'
        return 'streaming'
    report['categories']={}
    for c in channels:
        row=report['categories'].setdefault(category(c),dict(total=0,current=0,withPrograms=0))
        row['total']+=1; row['current']+=c['id'] in current; row['withPrograms']+=c['id'] in merged
    report['missingCurrentIds']=[c['id'] for c in channels if c['id'] not in current]
    if not results: report['error']='No source processed successfully; inspect source statuses.'
    Path(args.out).write_text(json.dumps(report,indent=2)); print(json.dumps({**report,"sources":[{k:v for k,v in r.items() if k not in ("inventory","unmatched","matchedIds")} for r in stats]},indent=2))
    if args.schedule and merged: Path(args.schedule).write_bytes(payload)
    return 0 if merged else 1
if __name__=='__main__': raise SystemExit(main())
