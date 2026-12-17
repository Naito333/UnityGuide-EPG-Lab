"""Validate geographic inputs without publishing unreviewed market assignments."""
import argparse, csv, json, tempfile, zipfile, io, hashlib
from pathlib import Path
from census_crosswalk import convert
from location_registry import compile_registry, load_optional
from regional import MARKETS

def gazetteer(path):
    with zipfile.ZipFile(path) as archive:
        names=[n for n in archive.namelist() if n.endswith('.txt')]
        if len(names)!=1: raise ValueError('Expected one Gazetteer text file')
        with archive.open(names[0]) as raw:
            f=io.TextIOWrapper(raw,encoding='utf-8-sig'); header=f.readline(); sep='|' if '|' in header else '\t'
            fields=[v.strip() for v in header.split(sep)]
            if not {'GEOID','USPS','NAME'}.issubset(fields): raise ValueError('Invalid Gazetteer schema')
            result={}
            for row in csv.DictReader(f,fieldnames=fields,delimiter=sep):
                key=row['GEOID'].strip()
                if len(key)!=5 or not key.isdigit() or key in result: raise ValueError('Invalid or duplicate county')
                result[key]=(row['USPS'].strip(),row['NAME'].strip())
            if not result: raise ValueError('Empty Gazetteer')
            return result

def audit(gaz, relationships, output, reviewed=None):
    counties=gazetteer(gaz); output=Path(output); output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        cross=Path(tmp)/'cross.csv'; stats={}; convert(relationships,cross,diagnostics=stats)
        with cross.open() as f: ids={r['county_fips'] for r in csv.DictReader(f)}
        report={'countyCount':len(counties),**stats,'relationshipCountiesAbsentFromGazetteer':sorted(ids-counties.keys()),'sha256':{Path(p).name:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest() for p in (gaz,relationships)}}
        if reviewed:
            data=compile_registry(cross,reviewed,MARKETS)
            candidate=output/'location-registry.candidate.json'; candidate.write_text(json.dumps(data,separators=(',',':'))); load_optional(candidate,MARKETS)
            report['matchedZCTAs']=sum(v['status']=='matched' for v in data['zips'].values())
        (output/'geographic-audit.json').write_text(json.dumps(report,indent=2)); return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('gazetteer'); p.add_argument('relationships'); p.add_argument('--output',default='geographic-review'); p.add_argument('--reviewed-county-markets'); a=p.parse_args(); print(json.dumps(audit(a.gazetteer,a.relationships,a.output,a.reviewed_county_markets),indent=2))
