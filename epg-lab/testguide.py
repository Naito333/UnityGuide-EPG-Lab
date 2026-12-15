"""Private, offline test guide. Never upload generated programming to public artifacts."""
import json,gzip
from pathlib import Path
from directory import stable
from consolidation import consolidate, metrics
from regional import classify, MARKETS
from market_registry import coverage

def bundle(report, schedules, sources):
    meta={s['id']:s for s in sources}
    entries=[]
    for e in report['candidateDirectory']['entries']:
        items=schedules.get(e['id'],())
        s=meta[e['source']]
        entries.append({**e,**classify(e),'market':s.get('coverage','Unknown'),'country':s.get('country','Unknown'),'category':'FAST' if e.get('platform') else 'Unclassified','programs':sorted(items)})
    return {'asOf':report['asOf'],'entries':consolidate(entries,False),'consolidated':consolidate(entries,now=report['asOf']),'register':report['verificationRegister'],'verified':False,'markets':MARKETS,'marketCoverage':coverage(entries,MARKETS,report['asOf'])}

def write_guide(path, data):
    # JSON is embedded as inert text; escape HTML delimiters to prevent injection.
    encoded=json.dumps(data,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    template=Path(__file__).with_name('test-guide.html').read_text(encoding="utf-8")
    Path(path).write_text(template.replace('/*DATA*/',encoded),encoding='utf-8')
    return {**metrics(data['entries'],data['consolidated']),'marketCoverage':data.get('marketCoverage',{}),'feeds':len(data['entries']),'programs':sum(len(e['programs']) for e in data['entries']),'gzipBytes':len(gzip.compress(encoded.encode()))}
