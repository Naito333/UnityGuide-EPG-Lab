"""Import reviewed station-market assignments from a nationwide CSV export.
City of license is deliberately not accepted as a market assignment.
"""
import argparse,csv,json,os,tempfile
from pathlib import Path
from market_registry import load_registry

def import_rows(input_path, output_path):
    output=Path(output_path)
    fields=['market','zone','call_sign','source']
    rows=set()
    for path in [output,Path(input_path)]:
        if not path.exists():
            if path==output: continue
            raise FileNotFoundError(path)
        with path.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f)
            if not set(fields).issubset(reader.fieldnames or []):
                raise ValueError('Explicit market, zone, call_sign and source required')
            for r in reader:
                rows.add(tuple(r[k].strip().upper() if k=='call_sign' else r[k].strip() for k in fields))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='',dir=output.parent,delete=False) as f:
        tmp=Path(f.name); w=csv.writer(f);w.writerow(fields);w.writerows(sorted(rows))
    try:
        from regional import MARKETS
        registry=load_registry(tmp,MARKETS)
        os.replace(tmp,output)
    finally:
        tmp.unlink(missing_ok=True)
    return {'importedRows':len(rows),'markets':len(registry),'stationAssignments':sum(len(v['stations'].split()) for v in registry.values())}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input');p.add_argument('--output',default='market-registry.csv');a=p.parse_args();print(json.dumps(import_rows(a.input,a.output),indent=2))
