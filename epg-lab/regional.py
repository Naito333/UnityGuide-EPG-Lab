"""Explicit pilot market station identities; source geography is not station geography."""
from station_identity import parse
from pathlib import Path
from market_registry import load_registry
MARKETS={
 'Salt Lake City':{'zone':'America/Denver','stations':'KTVX KUTV KSL KSTU KUED KUCW'},
 'New York City':{'zone':'America/New_York','stations':'WABC WCBS WNBC WNYW WNET WPIX'},
 'Los Angeles':{'zone':'America/Los_Angeles','stations':'KABC KCBS KNBC KTTV KOCE KTLA'},
 'Chicago':{'zone':'America/Chicago','stations':'WLS WBBM WMAQ WFLD WTTW WGN'},
}
MARKETS=load_registry(Path(__file__).with_name("market-registry.csv"), MARKETS)
def classify(e):
    # Explicit registry membership permits exact calls from mixed terrestrial feeds.
    # Unknown calls require local-source evidence; FAST feeds never qualify.
    fid=e.get('feedId',''); names=e.get('names',[])+[e.get('name','')]
    local_source='.us_locals' in fid.lower() or e.get('source')=='epgtalk-local'
    known={call for v in MARKETS.values() for call in v['stations'].split()}
    calls=set()
    if not (e.get('platform') or e.get('distributionPlatform')):
        for n in names+[fid.split('.')[0]]:
            m=parse(n)
            if m and (local_source or m[0] in known): calls.add(m[0])
    markets=[m for m,v in MARKETS.items() if calls.intersection(v['stations'].split())]
    return {'stationMarkets':markets,'geoKind':'local' if calls or (local_source and not (e.get('platform') or e.get('distributionPlatform'))) else 'unverified','callSigns':sorted(calls)}
