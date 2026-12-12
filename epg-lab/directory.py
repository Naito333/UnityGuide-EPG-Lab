"""Diagnostic directory and durable review register; no automatic identity merges."""
import hashlib, json, re
from collections import defaultdict
from pathlib import Path

STATUSES = ['Pending','Confirmed inaccurate','Confirmed independent','Confirmed equivalent','Resolved']
def stable(*parts):
    return hashlib.sha256(json.dumps(parts,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:24]

def build(report, channels, previous=None):
    targets={c['id']:c for c in channels}; entries=[]; groups=defaultdict(set); issues={}
    def issue(kind, group, feeds):
        feeds=sorted(set(feeds)); key=stable(kind,group,feeds)
        row=issues.setdefault(key,dict(id=key,kind=kind,group=group,feeds=feeds,occurrences=0))
        row['occurrences']+=1
    for source in report['sources']:
        sid=source['id']; coverage={x['feedId']:x for x in source.get('variantCoverage',[])}
        for feed in source.get('inventory',[]):
            fid=feed['feedId']; key=stable(sid,fid); names=feed['names']; platform=feed.get('platform'); cov=coverage.get(fid,{})
            related=sorted(set(feed.get('matches',[])))
            # Name grouping is diagnostic only, never a channel mapping.
            name=names[0] if names else fid
            label=re.sub(r'\s*\((?:plex|pluto tv|tubi|samsung tv plus|roku)\)\s*$','',name,flags=re.I)
            label=re.sub(r'\s+(?:HD|SD|FHD|UHD|4K)$','',label,flags=re.I).strip().casefold()
            keys=['target:'+x for x in related] or ['name:'+label]
            for g in keys: groups[g].add(key)
            entries.append(dict(id=key,source=sid,feedId=fid,name=name,names=names,platform=platform,groups=keys,current=cov.get('current',False),programCount=cov.get('programCount',0),resolutions=feed.get('resolutions',[]),feedLabels=feed.get('feedLabels',[])))
        for b in source.get('blockedAssociations',[]):
            for target in b['targetIds']: issue('identity','target:'+target,[stable(sid,b['feedId'])])
    for d in report.get('conflictAnalysis',{}).get('details',[]):
        sources=set(d['incoming']['sources'])
        for p in d['competing']: sources.update(p['sources'])
        issue(d['classification'],'target:'+d['channelId'],['source:'+s for s in sources])
    now=report['asOf']; old={x['id']:dict(x) for x in (previous or {}).get('entries',[])}
    for key, row in issues.items():
        prior=old.get(key,{})
        status=prior.get('status','Pending')
        history=list(prior.get('history',[]))
        if status=='Resolved' and not prior.get('active',False):
            history.append(dict(at=now,status=status)); status='Pending'
        old[key]={**prior,**row,'firstDetected':prior.get('firstDetected',now),'lastDetected':now,'occurrences':prior.get('occurrences',0)+(row['occurrences'] if prior.get('lastDetected')!=now else 0),'status':status,'notes':prior.get('notes',''),'resolution':prior.get('resolution',''),'history':history,'active':True}
    for key,row in old.items():
        if key not in issues: row['active']=False
    ordered=sorted(old.values(),key=lambda x:(STATUSES.index(x['status']) if x['status'] in STATUSES else 0,-x['occurrences'],-x['lastDetected'],x['id']))
    return dict(entries=entries,groups=[dict(id=k,name=targets.get(k[7:],{}).get('name',k.split(':',1)[1]),members=sorted(v)) for k,v in sorted(groups.items())],verified=False),dict(entries=ordered)
