"""Private snapshot delivery. No upload or cloud dependencies."""
import json, gzip, hashlib, os, tempfile
from pathlib import Path
from testguide import write_guide
from shared_delivery import split, pack_rows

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
    pool=split(data['entries']) if all('id' in e for e in data['entries']) else None
    if pool is not None:
        parts['consolidated']=pack_rows(data['consolidated'],pool)
        parts['entries']=pool['feeds']
        parts['schedules']=pool['schedules']
        parts['indexes']={k:pool[k] for k in ('national','markets','providers')}
    files={}
    for key,value in parts.items():
        raw=encode(value); digest=hashlib.sha256(raw).hexdigest(); filename=f'{key}-{digest}.json'
        atomic(root/filename,raw)
        files[key]={'file':filename,'bytes':len(raw),'gzipBytes':len(gzip.compress(raw)),'sha256':digest}
    current={'asOf':data['asOf'],'expiresAt':data['asOf']+21600,'sources':ok,'activeFeeds':active,'files':files}
    previous=old['current'] if old and old['current']!=current else old.get('previous') if old else None
    template=Path(__file__).with_name('test-guide.html').read_text(encoding='utf-8')
    template=template.replace('<option value="raw">Original feeds</option><option value="combined">Consolidated candidates</option>','<option value="combined">Consolidated candidates</option><option value="raw">Original feeds</option>').replace('d.entries.map(fn)','d.consolidated.flatMap(e=>e.variants||[e]).map(fn)').replace("$('view').onchange=()=>{page=0;render()}","$('view').onchange=async()=>{if($('view').value==='raw'&&!d.entries){try{d.entries=await loadDiagnostics()}catch(e){$('view').value='combined';alert(e.message)}}page=0;render()}").replace("if([...$(id).options].some(o=>o.value===saved[id]))","if(id!=='view'&&[...$(id).options].some(o=>o.value===saved[id]))").replace('/*DATA*/','null').replace("const d=JSON.parse(document.getElementById('data').textContent), $=", "const d=await loadSnapshot(), $=").replace('<script>\n','<script type="module">\n'+LOADER+'\n',1)
    atomic(root/'index.html',template.encode())
    new={'schema':1,'scope':scope,'current':current,'previous':previous}
    atomic(manifest,encode(new))
    # Keep current and previous files; give open readers a six-hour grace period.
    import time
    keep={f['file'] for snap in (current,previous) if snap for f in snap['files'].values()}
    removed=0
    for path in root.glob('*.json'):
        import re
        if re.fullmatch(r'(metadata|entries|consolidated|schedules|indexes)-[a-f0-9]{64}\.json',path.name) and path.name not in keep and time.time()-path.stat().st_mtime>21600:
            path.unlink(); removed+=1
    return {'status':'published-private','activeFeeds':active,'manifestBytes':manifest.stat().st_size,'gzipBytes':sum(x['gzipBytes'] for x in files.values()),'files':files,'retainedBytes':sum(p.stat().st_size for p in root.glob('*.json')),'previousAvailable':bool(previous),'removedFiles':removed,'initialGzipBytes':sum(files[k]['gzipBytes'] for k in ('metadata','consolidated','schedules') if k in files), 'sharedScheduleCount':len(pool['schedules']) if pool is not None else None, 'indexGzipBytes':files.get('indexes',{}).get('gzipBytes',0),'diagnosticGzipBytes':files['entries']['gzipBytes']}

LOADER=r'''let diagnosticFile,schedulePool;
function hydrate(e){if(!e.schedule)return e;if(!schedulePool||!Object.hasOwn(schedulePool,e.schedule))throw Error("Missing schedule");return {...e,programs:schedulePool[e.schedule],...(e.variants?{variants:e.variants.map(hydrate)}:{})}}
async function fetchPart(f){
 if(!/^(metadata|entries|consolidated|schedules|indexes)-[a-f0-9]{64}\.json$/.test(f.file))throw Error('Invalid file');
 const r=await fetch(f.file,{cache:'force-cache'});if(!r.ok)throw Error('Missing bundle');const b=await r.arrayBuffer();
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');if(hash!==f.sha256)throw Error('Integrity mismatch');return JSON.parse(new TextDecoder().decode(b));
}
async function loadDiagnostics(){const raw=await fetchPart(diagnosticFile);return Array.isArray(raw)?raw:Object.values(raw).map(hydrate)}
async function loadSnapshot(){
 const status=document.getElementById('status');
 try {
 const r=await fetch('manifest.json',{cache:'no-cache'});if(!r.ok)throw Error('Manifest unavailable');const m=await r.json();if(m.schema!==1)throw Error('Unknown schema');
 for(const [kind,s] of [['current',m.current],['previous',m.previous]]){if(!s)continue;try{
 const [metadata,consolidated]=await Promise.all(['metadata','consolidated'].map(k=>fetchPart(s.files[k])));schedulePool=s.files.schedules?await fetchPart(s.files.schedules):null;diagnosticFile=s.files.entries;
 const note=document.createElement('p');const update=()=>note.textContent='External snapshot: '+kind+(Date.now()/1000>=s.expiresAt?' · STALE — reload for updated schedules':'');update();document.querySelector('header').before(note);setInterval(()=>{if(!document.hidden)update()},30000);return {...metadata,entries:null,consolidated:consolidated.map(hydrate)};
 }catch(e){console.warn(kind,e);}}
 throw Error('No valid snapshot');
 }catch(e){status.textContent='Guide unavailable: '+e.message;throw e;}
}'''
