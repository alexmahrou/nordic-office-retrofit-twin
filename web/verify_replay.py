"""Smoke and physics conservation checks against the running loopback server."""
import argparse, json, math, urllib.request
ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=8107)
url=f'http://127.0.0.1:{ap.parse_args().port}'
def get(q):
    with urllib.request.urlopen(url+q,timeout=20) as r:return json.load(r)
geo=get('/world.geojson')
assert geo['type']=='FeatureCollection' and len(geo['features'])>100
base=get('/api/plan?budget=80')
s=get('/api/replay?budget=80&date=2024-06-21')
old=get('/api/replay?budget=0&date=2024-06-21')
assert len(s['windows'])==265
assert s['baseline']==old['baseline'] and s['dni']==old['dni'] and not any(old['blocked'])
assert s['dni'][8]==845.4 and s['baseline'][8]==233.115 and s['blocked'][8]==52.504
assert all(0<=v<=b for b,v in zip(s['baseline'],s['blocked']))
for i in range(24):
    assert math.isclose(sum(x[0][i] for x in s['windows'].values()),s['baseline'][i],abs_tol=.02)
    assert math.isclose(sum(x[1][i] for x in s['windows'].values()),s['blocked'][i],abs_tol=.02)
impacted={tag for tag,vals in s['windows'].items() if any(vals[1])}
assert impacted and impacted<={r['tag'] for r in base['rows']}
mar=get('/api/replay?scope=SE&level=Level_03&budget=25&date=2024-03-20')
assert len(mar['windows'])==33 and mar['dni']!=s['dni']
print('REPLAY_PASS',len(geo['features']),len(impacted),s['baseline'][8],s['blocked'][8])
