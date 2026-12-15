"""Explicit pilot market station identities; source geography is not station geography."""
import re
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
    # Only exact station identifiers, never substring matches or provider news channels.
    fid=e.get('feedId',''); names=e.get('names',[])+[e.get('name','')]
    local_source='.us_locals' in fid or e.get('source')=='epgtalk-local'
    calls=set()
    if local_source and not e.get('platform'):
        for n in names+[fid.split('.')[0]]:
            m=re.fullmatch(r'([KW][A-Z]{2,3})(?:-(?:DT|TV))?',n.strip(),re.I)
            if m: calls.add(m[1].upper())
    markets=[m for m,v in MARKETS.items() if calls.intersection(v['stations'].split())]
    return {'stationMarkets':markets,'geoKind':'local' if local_source else 'unverified','callSigns':sorted(calls)}
