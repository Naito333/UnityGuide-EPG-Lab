"""Convert Census 2020 ZCTA/county relationship data to location_registry input.
ZCTAs approximate ZIP geography; they are not USPS delivery ZIP boundaries.
Retain every positive-land-area county intersection, without choosing a market.
"""
import argparse
import csv
import re
from pathlib import Path

SOURCE = 'https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt'

def convert(source, output, *, diagnostics=None):
    pairs = set()
    skipped = 0
    with Path(source).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, delimiter='|')
        required = {'GEOID_ZCTA5_20', 'GEOID_COUNTY_20', 'AREALAND_PART'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError('Unexpected Census relationship file columns')
        for row in reader:
            z, c = (row[k].strip() for k in ('GEOID_ZCTA5_20', 'GEOID_COUNTY_20'))
            if not re.fullmatch(r'[0-9]{5}', c) or (z and not re.fullmatch(r'[0-9]{5}', z)):
                raise ValueError('Invalid Census geographic identifier')
            area = int(row['AREALAND_PART'])
            if area < 0: raise ValueError('Negative intersection area')
            if not z:
                skipped += 1
                continue
            if area: pairs.add((z,c))
    if not pairs: raise ValueError('No positive-land-area intersections')
    with Path(output).open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['zip','county_fips','source'])
        writer.writerows((z,c,SOURCE) for z,c in sorted(pairs))
    if diagnostics is not None:
        diagnostics.update(skipped_without_zcta=skipped, intersections=len(pairs))
    return len(pairs)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input'); p.add_argument('output'); a = p.parse_args()
    stats = {}
    convert(a.input,a.output,diagnostics=stats)
    print(stats)
