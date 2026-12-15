"""Restore and verify only synthetic snapshots from the fixed staging origin."""
import hashlib, json, re, sys, subprocess, tempfile
from pathlib import Path
ORIGIN='https://unityguide-epg-staging.dlgustafson1.workers.dev/'
LIMIT=25*1024*1024

def fetch(name):
    # Use the same HTTP client as the successful V22 manifest check.
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/'asset'
        subprocess.run(['curl','--fail','--silent','--show-error',
                        '--connect-timeout','10','--max-time','30',
                        '--max-filesize',str(LIMIT),'--retry','2',
                        '--output',str(target),ORIGIN+name],check=True)
        raw=target.read_bytes()
    if len(raw)>LIMIT: raise ValueError('Asset too large')
    return raw

def verify(raw,desc):
    if len(raw)!=desc['bytes'] or hashlib.sha256(raw).hexdigest()!=desc['sha256']: raise ValueError('Asset integrity failure')
    return raw

def restore(root,read=fetch):
    root=Path(root); root.mkdir(exist_ok=False)
    raw=read('manifest.json'); m=json.loads(raw)
    if m['schema']!=1 or not m['current']: raise ValueError('Unsupported manifest')
    def asset(d):
        n=d['file']
        if not re.fullmatch(r'[a-z0-9-]+\.json',n) or n=='manifest.json': raise ValueError('Unsafe asset name')
        b=verify(read(n),d); (root/n).write_bytes(b); return b
    # Restore current only; it becomes previous on publication.
    s=m['current']
    if s['sources']!=['synthetic']: raise ValueError('Non-synthetic snapshot')
    for d in json.loads(asset(s['catalog'])).values(): asset(d)
    m['previous']=None
    (root/'manifest.json').write_text(json.dumps(m))
    return raw

def validate(root):
    root=Path(root); files=list(root.iterdir())
    if len(files)>20000 or any(not p.is_file() or p.stat().st_size>LIMIT for p in files): raise ValueError('Free asset limit exceeded')
    m=json.loads((root/'manifest.json').read_bytes())
    for s in (m['current'],m['previous']):
        if not s or s['sources']!=['synthetic'] or s['activeFeeds']!=86: raise ValueError('Invalid synthetic snapshot')
        for d in json.loads(verify((root/s['catalog']['file']).read_bytes(),s['catalog'])).values(): verify((root/d['file']).read_bytes(),d)
    if m['current']['asOf']<=m['previous']['asOf']: raise ValueError('Snapshot did not advance')
    return m

if __name__=='__main__':
    mode=sys.argv[1]; root=Path('staging-assets'); baseline=Path('/tmp/staging-baseline.json')
    if mode=='prepare':
        from staging_fixture import build
        baseline.write_bytes(restore(root)); build(root); validate(root)
    elif mode=='failure':
        # Corrupt a referenced asset and require validation to reject it.
        m=validate(root); d=m['current']['catalog']; (root/d['file']).write_bytes(b'corrupt')
        try: validate(root)
        except ValueError: pass
        else: raise RuntimeError('Corruption was accepted')
        if fetch('manifest.json')!=baseline.read_bytes(): raise RuntimeError('Remote manifest changed')
        print('Corruption rejected; remote manifest unchanged; deployment skipped')
    elif mode=='verify':
        m=validate(root)
        if json.loads(fetch('manifest.json'))!=m: raise ValueError('Remote manifest differs')
        for s in (m['current'],m['previous']):
            for d in json.loads(verify(fetch(s['catalog']['file']),s['catalog'])).values(): verify(fetch(d['file']),d)
        print('Both remote snapshots verified')
    else: raise ValueError('Unknown mode')
