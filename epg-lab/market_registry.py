"""Load reviewed, locally supplied station-market data; no network or paid dependency."""
import csv,re
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

def load_registry(path, base):
    result={k:{**v} for k,v in base.items()}
    path=Path(path)
    if not path.exists(): return result
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not {'market','zone','call_sign','source'}.issubset(reader.fieldnames or []):
            raise ValueError('Registry requires market,zone,call_sign,source')
        for row in reader:
            market,zone,call,source=(row[k].strip() for k in ('market','zone','call_sign','source'))
            call=call.upper()
            if not market or not source or not re.fullmatch(r'[KW](?:[A-Z]{2,3}|[0-9]{2}[A-Z]{2,3})',call): raise ValueError('Invalid registry row')
            # Windows may lack IANA tzdata; validate syntax here, browser handles IANA zones.
            if not re.fullmatch(r'[A-Za-z_+-]+(?:/[A-Za-z_+0-9-]+)+',zone): raise ValueError('Invalid time zone')
            try: ZoneInfo(zone)
            except ZoneInfoNotFoundError:
                if Path('/usr/share/zoneinfo').exists(): raise ValueError('Unknown time zone: '+zone)
            v=result.setdefault(market,{'zone':zone,'stations':'','sources':[]})
            if v['zone']!=zone: raise ValueError('Conflicting market time zones: '+market)
            v['stations']=' '.join(sorted(set(v['stations'].split())|{call}))
            v['sources']=sorted(set(v.get('sources',[]))|{source})
    return result

def coverage(entries,markets,now):
    result={}
    for market,v in markets.items():
        expected=set(v['stations'].split()); found=set(); current=set()
        for e in entries:
            if market not in e.get('stationMarkets',[]): continue
            calls=expected.intersection(e.get('callSigns',[])); found.update(calls)
            if any(p[0]<=now<p[1] for p in e.get('programs',[])): current.update(calls)
        result[market]={'expected':len(expected),'identified':len(found),'current':len(current),'missing':sorted(expected-found),'withoutCurrent':sorted(found-current)}
    return result
