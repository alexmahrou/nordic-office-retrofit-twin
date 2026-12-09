"""Evaluate eligible exterior openings on every modeled level using the pilot's physics."""
import collections
import datetime as dt
import json
import math
import time
from pathlib import Path
import numpy as np
from precompute import area, incident, reads, score, solar, types, LAT, LON

D = Path(__file__).resolve().parent
DATA = json.loads((D / 'oriented-exterior.json').read_text(encoding='utf-8-sig'))
assert np.allclose(DATA['north'], (0, 1))
POINTS = ['NE','E','SE','S','SW','W','NW','N']
def aspect(deg):
    return POINTS[int(((deg + 22.5) % 360) // 45)-1]
weather = {k:reads(y,b) for y,b,k in [(2023,True,'summerFit'),(2023,False,'winterFit'),(2024,True,'summerCheck'),(2024,False,'winterCheck')]}
totals = {k:0. for k in weather}
windows = sorted(DATA['windows'], key=lambda x:(x['level'],x['az'],x['tag']))
assert len({x['guid'] for x in windows})==len(windows)
assert len({x['tag'] for x in windows})==len(windows)
counts = collections.Counter()
cache = {}
start = time.monotonic()
for i, w in enumerate(windows):
    w['aspect'] = aspect(w['az'])
    counts[w['aspect']] += 1
    # Refuse approximate deduplication: only reuse scores for the same normalized inputs.
    key = tuple([w['w'],w['h'],*w['n'],*w['u']])
    if key not in cache:
        inc = {k:incident(w,s,v) for k,(s,v) in weather.items()}
        base = {k:float(a[-1].sum()) for k,a in inc.items()}
        opts = [dict(o,area=area(w,o),**{k:score(w,o,a) for k,a in inc.items()}) for o in types()]
        cache[key] = base, opts
    w['base'],w['options'] = cache[key]
    for k,v in w['base'].items():
        totals[k] += v
    if i%25==24:
        print(i+1,round(time.monotonic()-start,1),flush=True)
data = dict(windows=windows,total=totals,scenario='Nordic reference design (not an occupied building)',lat=LAT,lon=LON,
            aspects=dict(counts), previewSun={str(h):solar(dt.datetime(2024,6,21,h)) for h in (12,15,18)})
dest=D/'building-catalog.json'
temp=dest.with_suffix('.tmp')
temp.write_text(json.dumps(data,allow_nan=False,separators=(',',':')),encoding='utf-8')
temp.replace(dest)
print('BUILDING_CATALOG',len(windows),counts,totals,round(time.monotonic()-start,2),flush=True)
