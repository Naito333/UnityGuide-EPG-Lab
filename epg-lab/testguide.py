"""Private, offline test guide. Never upload generated programming to public artifacts."""
import json,gzip
from pathlib import Path
from directory import stable
from consolidation import consolidate, metrics
from regional import classify, MARKETS
from market_registry import coverage
from providers import select, PROVIDERS

def bundle(report, schedules, sources, market=None, providers=None, observed_only=False, include_unknown=False, plex_links=None):
    meta={s['id']:s for s in sources}
    entries=[]
    for e in report['candidateDirectory']['entries']:
        items=schedules.get(e['id'],())
        s=meta[e['source']]
        entries.append({**e,**classify(e),'market':s.get('coverage','Unknown'),'country':s.get('country','Unknown'),'category':'FAST' if e.get('platform') else 'Unclassified','programs':sorted(items)})
    all_coverage=coverage(entries,MARKETS,report['asOf'])
    if market:
        if market not in MARKETS: raise ValueError('Unknown guide market: '+market)
        entries=[e for e in entries if e['geoKind']!='local' or market in e['stationMarkets']]
    before=len(entries)
    entries=select(entries,providers,observed_only,include_unknown)
    return {'providerScope':{'selected':sorted(providers) if providers is not None else None,'observedOnly':observed_only,'includeUnknown':include_unknown,'before':before,'after':len(entries)},'providerLabels':PROVIDERS,'asOf':report['asOf'],'entries':consolidate(entries,False,plex_links=plex_links),'consolidated':consolidate(entries,now=report['asOf'],plex_links=plex_links),'register':report['verificationRegister'],'verified':False,'markets':{market:MARKETS[market]} if market else MARKETS,'marketCoverage':{market:all_coverage[market]} if market else all_coverage}

def write_guide(path, data):
    # JSON is embedded as inert text; escape HTML delimiters to prevent injection.
    encoded=json.dumps(data,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    template=Path(__file__).with_name('test-guide.html').read_text(encoding="utf-8")
    Path(path).write_text(template.replace('/*DATA*/',encoded),encoding='utf-8')
    return {**metrics(data['entries'],data['consolidated']),'providerScope':data.get('providerScope',{}),'marketCoverage':data.get('marketCoverage',{}),'feeds':len(data['entries']),'programs':sum(len(e['programs']) for e in data['entries']),'gzipBytes':len(gzip.compress(encoded.encode()))}
