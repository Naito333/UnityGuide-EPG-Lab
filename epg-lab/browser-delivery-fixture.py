import sys,time
from delivery import export
now=int(time.time())
base=dict(source='fixture',feedId='fixture',names=['Fixture'],market='US',category='FAST',groups=[],stationMarkets=[])
a=dict(base,id='a',name='Fixture Plex',platform='plex',programs=[(now-60,now+600,'Plex program')],links=[dict(provider='plex',url='https://example.com/plex')],agrees=True)
b=dict(base,id='b',name='Fixture local',platform=None,programs=[(now-60,now+600,'Local program')],searchLinks=[dict(provider='youtube-tv',url='https://tv.youtube.com/search/KUTV',kind='search')],agrees=False)
row=dict(a,id='combined',defaultVariant='a',variants=[a,b],platforms=['plex'])
data=dict(entries=[a,b],consolidated=[row],asOf=now,register=dict(entries=[]),markets={},providerLabels={'plex':'Plex','youtube-tv':'YouTube TV'},providerScope=dict(selected=None,observedOnly=False,includeUnknown=False))
assert export(sys.argv[1],data,dict(sources=[dict(id='fixture',status='ok')]))['status']=='published-private'
