"""Bounded static schedule packs; no runtime worker or paid storage required."""
from shared_delivery import encode
import hashlib

def packs(pool, limit=16, byte_limit=256*1024):
    parts={}; lookup={}; batch={}
    def flush():
        if not batch:return
        key='pack-'+hashlib.sha256(encode(batch)).hexdigest()
        parts[key]=dict(batch)
        lookup.update({k:key for k in batch});batch.clear()
    for key,value in pool['schedules'].items():
        if batch and (len(batch)>=limit or len(encode({**batch,key:value}))>byte_limit):flush()
        batch[key]=value
    flush()
    return parts,lookup
