"""Private snapshot delivery. No upload or cloud dependencies."""
import json, gzip, hashlib, os, tempfile
from pathlib import Path
from testguide import write_guide
from shared_delivery import split, pack_rows
from selective_delivery import LOADER as SELECTIVE_LOADER
from batch_delivery import packs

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
    def expand(s):
        if s and 'catalog' in s:
            raw=(root/s['catalog']['file']).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=s['catalog']['sha256']: raise ValueError('Invalid catalog')
            return {**s,'files':json.loads(raw)}
        return s
    if old:
        old['current']=expand(old['current']);old['previous']=expand(old.get('previous'))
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
        packed,lookup=packs(pool)
        parts.update(packed)
        parts['lookup']=lookup
        parts['indexes']={k:pool[k] for k in ('national','markets','providers')}
    files={}
    for key,value in parts.items():
        raw=encode(value); digest=hashlib.sha256(raw).hexdigest(); filename=f'{key}-{digest}.json'
        atomic(root/filename,raw)
        files[key]={'file':filename,'bytes':len(raw),'gzipBytes':len(gzip.compress(raw)),'sha256':digest}
    def catalog(files):
        raw=encode(files);digest=hashlib.sha256(raw).hexdigest();name=f'catalog-{digest}.json';atomic(root/name,raw)
        return {'file':name,'sha256':digest,'bytes':len(raw),'gzipBytes':len(gzip.compress(raw))}
    current={'asOf':data['asOf'],'expiresAt':data['asOf']+21600,'sources':ok,'activeFeeds':active,'files':files}
    previous=old['current'] if old and old['current']!=current else old.get('previous') if old else None
    template=Path(__file__).with_name('test-guide.html').read_text(encoding='utf-8')
    template=template.replace('<option value="raw">Original feeds</option><option value="combined">Consolidated candidates</option>','<option value="combined">Consolidated candidates</option><option value="raw">Original feeds</option>').replace('d.entries.map(fn)','d.consolidated.flatMap(e=>e.variants||[e]).map(fn)').replace("$('view').onchange=()=>{page=0;render()}","$('view').onchange=async()=>{if($('view').value==='raw'&&!d.entries){try{d.entries=await loadDiagnostics()}catch(e){$('view').value='combined';alert(e.message)}}page=0;render()}").replace("if([...$(id).options].some(o=>o.value===saved[id]))","if(id!=='view'&&[...$(id).options].some(o=>o.value===saved[id]))").replace('/*DATA*/','null').replace("const d=JSON.parse(document.getElementById('data').textContent), $=", "const d=await loadSnapshot(), $=").replace('<script>\n','<script type="module">\n'+SELECTIVE_LOADER+'\n',1)
    # Preserve metadata filtering, but retrieve only the visible selected variant.
    template=template.replace("function render(){", "let renderEpoch=0;async function render(){const epoch=++renderEpoch;")
    template=template.replace("sel.value=choices[e.id]??sel.value;selected=e.variants[Number(sel.value)]||e;", "const eligible=e.variants.map((v,i)=>[v,i]).filter(([v])=>!$('provider').value||label(v)===$('provider').value);const preferred=choices[e.id]??sel.value;sel.value=eligible.some(([v,i])=>String(i)===String(preferred))?preferred:(eligible[0]?.[1]??sel.value);selected=e.variants[Number(sel.value)]||e;")
    template=template.replace("const s=node('section','',a),items=selected.programs.filter", "const s=node('section','',a);const loading=node('div','Loading schedule…',s);getSchedule(selected).then(programs=>{if(epoch!==renderEpoch)return;loading.remove();const items=programs.filter")
    template=template.replace("fmt(p[1]),n)}}}for(const i", "fmt(p[1]),n)}}).catch(err=>{if(epoch===renderEpoch)loading.textContent='Schedule unavailable: '+err.message});}}for(const i")
    location_script=Path(__file__).with_name('regional_location.js').read_text(encoding='utf-8')
    template=template.replace('const d=await loadSnapshot()',location_script+'\nconst d=await loadSnapshot()',1)
    template=template.replace('render();setInterval(render,30000);',"installRegionalLocation(d,$('region'),$('scope'),render);render();setInterval(render,30000);",1)
    atomic(root/'index.html',template.encode())
    def compact(s):
        return {**{k:v for k,v in s.items() if k not in ('files','catalog')},'catalog':catalog(s['files'])} if s else None
    new={'schema':1,'scope':scope,'current':compact(current),'previous':compact(previous)}
    atomic(manifest,encode(new))
    # Keep current and previous files; give open readers a six-hour grace period.
    import time
    keep={f['file'] for snap in (current,previous) if snap for f in snap['files'].values()}
    keep.update(s['catalog']['file'] for s in (new['current'],new['previous']) if s)
    removed=0
    for path in root.glob('*.json'):
        import re
        if re.fullmatch(r'(metadata|entries|consolidated|schedules|indexes|lookup|catalog|pack-[a-f0-9]{64}|schedule-[a-f0-9]{64})-[a-f0-9]{64}\.json',path.name) and path.name not in keep and time.time()-path.stat().st_mtime>21600:
            path.unlink(); removed+=1
    return {'status':'published-private','activeFeeds':active,'manifestBytes':manifest.stat().st_size,'gzipBytes':sum(x['gzipBytes'] for x in files.values()),'files':files,'retainedBytes':sum(p.stat().st_size for p in root.glob('*.json')),'previousAvailable':bool(previous),'removedFiles':removed,'initialGzipBytes':sum(files[k]['gzipBytes'] for k in ('metadata','consolidated','schedules') if k in files), 'scheduleObjectCount':sum(k.startswith('pack-') for k in files),'packCount':sum(k.startswith('pack-') for k in files),'catalogGzipBytes':new['current']['catalog']['gzipBytes'],'lookupGzipBytes':files.get('lookup',{}).get('gzipBytes',0),'scheduleObjectGzipBytes':sum(v['gzipBytes'] for k,v in files.items() if k.startswith('pack-')),'sharedScheduleCount':len(pool['schedules']) if pool is not None else None, 'indexGzipBytes':files.get('indexes',{}).get('gzipBytes',0),'diagnosticGzipBytes':files['entries']['gzipBytes']}

