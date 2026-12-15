"""Content-addressed schedule pool and reusable selection indexes (private lab)."""
import hashlib,json,gzip
from collections import defaultdict

def encode(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()

def split(entries):
    schedules={}; feeds={}; markets=defaultdict(list); providers=defaultdict(list); national=[]
    for e in entries:
        key=e['id']; raw=encode(e['programs']); digest=hashlib.sha256(raw).hexdigest()
        schedules[digest]=e['programs']; feeds[key]={k:v for k,v in e.items() if k!='programs'}|{'schedule':digest}
        if e.get('geoKind')=='local':
            for m in e.get('stationMarkets',[]): markets[m].append(key)
        else: national.append(key)
        for p in e.get('providerEvidence',[]): providers[p['provider']].append(key)
    return {'schedules':schedules,'feeds':feeds,'national':sorted(national),'markets':{k:sorted(set(v)) for k,v in markets.items()},'providers':{k:sorted(set(v)) for k,v in providers.items()}}

def select(pool,market=None,providers=None):
    ids=set(pool['feeds']) if market is None else set(pool['national'])|set(pool['markets'].get(market,[]))
    if providers is not None: ids &= {i for p in providers for i in pool['providers'].get(p,[])}
    return [{k:v for k,v in pool['feeds'][i].items() if k!='schedule'}|{'programs':pool['schedules'][pool['feeds'][i]['schedule']]} for i in sorted(ids)]

def pack_rows(rows,pool):
    def pack(e):
        raw=encode(e['programs']); digest=hashlib.sha256(raw).hexdigest(); pool['schedules'][digest]=e['programs']
        return {k:v for k,v in e.items() if k not in ('programs','variants')}|{'schedule':digest}|({'variants':[pack(v) for v in e['variants']]} if 'variants' in e else {})
    return [pack(e) for e in rows]
