"""Provider evidence is separate from EPG source identity."""
PROVIDERS={'plex':'Plex','pluto':'Pluto TV','samsung':'Samsung TV Plus','tubi':'Tubi','roku':'The Roku Channel','starlite':'Starlite TV','youtube-tv':'YouTube TV','prime':'Prime Video'}
# Observed channel availability, not a claim of autoplay or nationwide access.
OBSERVED={('plex','buzzr'),('pluto','buzzr'),('plex','stargate by mgm'),('plex','farscape'),('pluto','pluto tv sci-fi'),('pluto','stargate')}
from consolidation import BUZZR, FARSCAPE

def evidence(e):
    p=e.get('platform'); name=e.get('name','').casefold()
    if not p: return []
    name=name.split(' (')[0].removesuffix(' stream')
    identity=(e.get('source'),e.get('feedId'))
    reviewed=(name=='buzzr' and identity in BUZZR and p in ('plex','pluto')) or (name=='farscape' and identity in FARSCAPE and p=='plex')
    return [{'provider':p,'status':'observed' if reviewed and (p,name) in OBSERVED else 'candidate'}]
def select(entries, providers=None, observed_only=False, include_unknown=False):
    out=[]
    for original in entries:
        e={**original,'providerEvidence':evidence(original),'searchLinks':search_links(original)}
        if providers is None and not observed_only: out.append(e); continue
        if any((providers is None or x['provider'] in providers) and (not observed_only or x['status']=='observed') for x in e['providerEvidence']): out.append(e)
        elif include_unknown and not e['providerEvidence']: out.append(e)
    return out

# User-confirmed search destination, not evidence of subscription or carriage.
from urllib.parse import quote
from regional import MARKETS
from station_identity import parse

def search_links(entry):
    if entry.get('geoKind')!='local' or entry.get('platform') or entry.get('distributionPlatform'):
        return []
    calls=entry.get('callSigns',[])
    if len(calls)!=1:
        return []
    call=calls[0]
    if parse(call)!=(call,None) or not any(call in MARKETS.get(m,{}).get('stations','').split() for m in entry.get('stationMarkets',[])):
        return []
    return [{'provider':'youtube-tv','url':'https://tv.youtube.com/search/'+quote(call,safe=''),'kind':'search','availability':'unverified'}]
