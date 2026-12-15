"""Private snapshot delivery. No upload or cloud dependencies."""
import json, gzip, hashlib, os, tempfile
from pathlib import Path
from testguide import write_guide

def encode(data):
    return json.dumps(data,ensure_ascii=True,separators=(',',':'),sort_keys=True).encode()

def atomic(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        name=f.name; f.write(content)
    try: os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)

def export(root,data,report):
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    manifest=root/'manifest.json'
    old=json.loads(manifest.read_text()) if manifest.exists() else None
    scope={'markets':sorted(data['markets']),'providers':data['providerScope']['selected'],'observedOnly':data['providerScope']['observedOnly'],'includeUnknown':data['providerScope']['includeUnknown']}
    if old and old['scope']!=scope: raise ValueError('Use a separate delivery directory for a different scope')
    active=sum(any(p[0]<=data['asOf']<p[1] for p in e['programs']) for e in data['entries'])
    ok=sorted(s['id'] for s in report['sources'] if s['status']=='ok')
    # Reject empty, older, or degraded source sets; preserve previous manifest.
    if not active or not ok or (old and (data['asOf']<old['current']['asOf'] or not set(old['current']['sources'])<=set(ok))):
        return {'status':'retained' if old else 'rejected','reason':'Empty, older or missing previously successful sources','activeFeeds':active}
    parts={'metadata':{k:v for k,v in data.items() if k not in ('entries','consolidated')},'entries':data['entries'],'consolidated':data['consolidated']}
    files={}
    for key,value in parts.items():
        raw=encode(value); digest=hashlib.sha256(raw).hexdigest(); filename=f'{key}-{digest}.json'
        atomic(root/filename,raw)
        files[key]={'file':filename,'bytes':len(raw),'gzipBytes':len(gzip.compress(raw)),'sha256':digest}
    current={'asOf':data['asOf'],'expiresAt':data['asOf']+21600,'sources':ok,'activeFeeds':active,'files':files}
    previous=old['current'] if old and old['current']!=current else old.get('previous') if old else None
    template=Path(__file__).with_name('test-guide.html').read_text(encoding='utf-8')
    template=template.replace('/*DATA*/','null').replace("const d=JSON.parse(document.getElementById('data').textContent), $=", "const d=await loadSnapshot(), $=").replace('<script>\n','<script type="module">\n'+LOADER+'\n',1)
    atomic(root/'index.html',template.encode())
    new={'schema':1,'scope':scope,'current':current,'previous':previous}
    atomic(manifest,encode(new))
    # Local test retains old immutable files to avoid races with open readers.
    return {'status':'published-private','activeFeeds':active,'manifestBytes':manifest.stat().st_size,'gzipBytes':sum(x['gzipBytes'] for x in files.values()),'files':files,'retainedBytes':sum(p.stat().st_size for p in root.glob('*.json')),'previousAvailable':bool(previous)}

LOADER=r'''async function loadSnapshot(){
 const status=document.getElementById('status');
 try {
  const r=await fetch('manifest.json',{cache:'no-store'});if(!r.ok)throw Error('Manifest unavailable');const m=await r.json();if(m.schema!==1)throw Error('Unknown schema');
  for(const [kind,s] of [['current',m.current],['previous',m.previous]]){if(!s)continue;try{
   const parts=await Promise.all(['metadata','entries','consolidated'].map(async k=>{const f=s.files[k];if(!/^(metadata|entries|consolidated)-[a-f0-9]{64}\.json$/.test(f.file))throw Error('Invalid file');const r=await fetch(f.file);if(!r.ok)throw Error('Missing bundle');const b=await r.arrayBuffer();const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');if(hash!==f.sha256)throw Error('Integrity mismatch');return JSON.parse(new TextDecoder().decode(b));}));
   const note=document.createElement('p');note.textContent='External snapshot: '+kind+(Date.now()/1000>=s.expiresAt?' · STALE — schedules may be incomplete':'');document.querySelector('header').before(note);return {...parts[0],entries:parts[1],consolidated:parts[2]};
  }catch(e){console.warn(kind,e);}}
  throw Error('No valid snapshot');
 }catch(e){status.textContent='Guide unavailable: '+e.message;throw e;}
}'''
