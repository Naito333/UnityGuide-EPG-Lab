"""Compile reviewed ZIP/county and county/market crosswalks without guessing.
ZIP inputs must be five-character strings; county IDs are five-digit FIPS.
No user location is collected by this build-time module.
"""
import csv, json, re, argparse
from collections import defaultdict
from pathlib import Path

def rows(path, fields):
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not set(fields).issubset(reader.fieldnames or []):
            raise ValueError('Missing columns: '+', '.join(fields))
        for row in reader:
            values = [row[k].strip() for k in fields]
            if not all(values): raise ValueError('Empty crosswalk field')
            yield values

def compile_registry(zip_counties, county_markets, markets):
    counties, zips = defaultdict(set), defaultdict(set)
    sources = set()
    for county, market, source in rows(county_markets, ['county_fips','market','source']):
        if not re.fullmatch(r'[0-9]{5}',county) or market not in markets:
            raise ValueError('Invalid county or unknown market: '+county+' '+market)
        counties[county].add(market); sources.add(source)
    for zipcode, county, source in rows(zip_counties, ['zip','county_fips','source']):
        if not all(re.fullmatch(r'[0-9]{5}',v) for v in (zipcode,county)):
            raise ValueError('Invalid ZIP or county identifier')
        zips[zipcode].add(county); sources.add(source)
    result = {}
    for zipcode, ids in sorted(zips.items()):
        candidates = sorted(set().union(*(counties[c] for c in ids)))
        complete = all(counties[c] for c in ids)
        result[zipcode] = {'markets':candidates,'status': 'matched' if complete and len(candidates)==1 else 'ambiguous' if complete and candidates else 'unmapped'}
    return {'schema':1,'sources':sorted(sources),'zips':result}

if __name__=='__main__':
    from regional import MARKETS
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('zip_counties');p.add_argument('county_markets');p.add_argument('output')
    a=p.parse_args(); data=compile_registry(a.zip_counties,a.county_markets,MARKETS)
    Path(a.output).write_text(json.dumps(data,separators=(',',':')),encoding='utf-8')


def load_optional(path, markets):
    """Load a reviewed crosswalk only; missing data leaves ZIP lookup disabled."""
    path = Path(path)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema') != 1 or not isinstance(data.get('zips'), dict) or not data.get('sources'):
        raise ValueError('Invalid location registry')
    for zipcode, match in data['zips'].items():
        candidates = match.get('markets', [])
        status = match.get('status')
        if (not re.fullmatch(r'[0-9]{5}', zipcode) or not isinstance(candidates, list)
            or any(m not in markets for m in candidates) or len(set(candidates)) != len(candidates)
            or status not in ('matched', 'ambiguous', 'unmapped')
            or (status == 'matched' and len(candidates) != 1)
            or (status == 'ambiguous' and len(candidates) < 2)):
            raise ValueError('Invalid location assignment: '+zipcode)
    return data
