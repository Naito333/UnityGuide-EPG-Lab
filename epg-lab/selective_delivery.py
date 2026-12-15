"""Private content-addressed schedule objects, independently retrievable."""
import hashlib
from shared_delivery import encode

def objects(pool):
    return {'schedule-'+digest: programs for digest,programs in pool['schedules'].items()}

# The browser fetches only the schedules for visible rows and the selected variant.
# The immutable object cache is shared across views within a snapshot.
LOADER = r'''
let diagnosticFile, schedulePool, snapshot, manifestVersion, objectCache=new Map(), packLookup={};
function hydrate(e){if(!e.schedule)return e;return {...e,programs:schedulePool?.[e.schedule]||[],...(e.variants?{variants:e.variants.map(hydrate)}:{})}}
async function fetchPart(f){
 if(!f||!/^(metadata|entries|consolidated|schedules|indexes|lookup|catalog|pack-[a-f0-9]{64}|schedule-[a-f0-9]{64})-[a-f0-9]{64}\.json$/.test(f.file))throw Error('Invalid file');
 const r=await fetch(f.file,{cache:'force-cache'});if(!r.ok)throw Error('Missing bundle');const b=await r.arrayBuffer();
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');if(hash!==f.sha256)throw Error('Integrity mismatch');return JSON.parse(new TextDecoder().decode(b));
}
async function getSchedule(e){if(!e.schedule)return e.programs||[];const key=packLookup[e.schedule]||'schedule-'+e.schedule;const f=snapshot.files[key];if(!f)return e.programs||[];if(!objectCache.has(key)){const p=fetchPart(f).catch(err=>{objectCache.delete(key);throw err});objectCache.set(key,p)}const data=await objectCache.get(key);return key.startsWith('pack-')?data[e.schedule]||[]:data}
async function loadDiagnostics(){const raw=await fetchPart(diagnosticFile);return Array.isArray(raw)?raw:Object.values(raw).map(hydrate)}
async function loadSnapshot(){
 const status=document.getElementById('status');
 try{const r=await fetch('manifest.json',{cache:'no-cache'});if(!r.ok)throw Error('Manifest unavailable');const m=await r.json();if(m.schema!==1)throw Error('Unknown schema');manifestVersion=m.current.asOf;
 for(const [kind,s] of [['current',m.current],['previous',m.previous]]){if(!s)continue;try{
 if(s.catalog)s.files=await fetchPart(s.catalog);packLookup=s.files.lookup?await fetchPart(s.files.lookup):{};
 const [metadata,consolidated]=await Promise.all(['metadata','consolidated'].map(k=>fetchPart(s.files[k])));schedulePool=s.files.schedules?await fetchPart(s.files.schedules):null;diagnosticFile=s.files.entries;snapshot=s;
 const note=document.createElement('p');const expected=(Math.floor((s.asOf-1020)/21600)+1)*21600+1020;const scheduled=metadata.publicationIntervalSeconds===21600;const due=scheduled?expected:s.expiresAt;const update=()=>note.textContent='External snapshot: '+kind+' · Last successful collection: '+new Date(s.asOf*1000).toLocaleString()+(scheduled?' · Next scheduled collection: '+new Date(expected*1000).toLocaleString():'')+(Date.now()/1000>=s.expiresAt?' · STALE — awaiting updated schedules':'');update();document.querySelector('header').before(note);setInterval(()=>{if(!document.hidden)update()},30000);
 let nextCheck=Math.max(Date.now()+60000,due*1000),checking=false;async function refresh(){if(document.hidden||checking||Date.now()<nextCheck)return;checking=true;nextCheck=Date.now()+300000;try{const r=await fetch('manifest.json',{cache:'no-cache'});if(r.ok){const latest=await r.json();if(latest.current.asOf>manifestVersion)location.reload()}}catch(e){console.warn(e)}finally{checking=false}}setInterval(refresh,60000);document.addEventListener('visibilitychange',refresh);
 return {...metadata,entries:null,consolidated:consolidated.map(hydrate)};
 }catch(e){console.warn(kind,e)}}throw Error('No valid snapshot');}catch(e){status.textContent='Guide unavailable: '+e.message;throw e}
}
'''
