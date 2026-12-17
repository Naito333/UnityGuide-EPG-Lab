"""Conservative station identity parsing; never merge programming by call sign."""
import re
PATTERN=re.compile(r'([KW](?:[A-Z]{2,3}|[0-9]{2}[A-Z]{2,3}))(?:-(?:DT|TV|LD|LP|CD|CA|D)([0-9]{1,2})?)?',re.I)
def parse(value):
    m=PATTERN.fullmatch(value.strip())
    return (m[1].upper(),int(m[2]) if m[2] else None) if m else None
