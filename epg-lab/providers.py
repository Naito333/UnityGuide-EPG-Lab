"""Provider evidence is separate from EPG source identity."""
PROVIDERS={'plex':'Plex','pluto':'Pluto TV','samsung':'Samsung TV Plus','tubi':'Tubi','roku':'The Roku Channel','starlite':'Starlite TV','youtube-tv':'YouTube TV','prime':'Prime Video'}
# Observed channel availability, not a claim of autoplay or nationwide access.
OBSERVED={('plex','buzzr'),('pluto','buzzr'),('plex','stargate by mgm'),('plex','farscape'),('pluto','pluto tv sci-fi'),('pluto','stargate')}
def evidence(e):
    p=e.get('platform'); name=e.get('name','').casefold()
    if not p: return []
    name=name.split(' (')[0].removesuffix(' stream')
    return [{'provider':p,'status':'observed' if (p,name) in OBSERVED else 'candidate'}]
def select(entries, providers=None, observed_only=False, include_unknown=False):
    out=[]
    for original in entries:
        e={**original,'providerEvidence':evidence(original),'searchLinks':search_links(original)}
        if providers is None and not observed_only: out.append(e); continue
        if any((providers is None or x['provider'] in providers) and (not observed_only or x['status']=='observed') for x in e['providerEvidence']): out.append(e)
        elif include_unknown and not e['providerEvidence']: out.append(e)
    return out

# User-confirmed search destination, not evidence of subscription or carriage.
SEARCH_LINKS={('Salt Lake City','KUTV'):'https://tv.youtube.com/search/KUTV'}

def search_links(entry):
    if entry.get('geoKind')!='local' or entry.get('platform') or entry.get('distributionPlatform'):
        return []
    calls=entry.get('callSigns',[])
    if len(calls)!=1:
        return []
    return [{'provider':'youtube-tv','url':url,'kind':'search','availability':'unverified'}
            for (market,call),url in SEARCH_LINKS.items()
            if call==calls[0] and market in entry.get('stationMarkets',[])]
