"""Regression test for the running loopback server."""
from pathlib import Path
import argparse,csv,io,json,urllib.request
from urllib.error import HTTPError
from pxr import Sdf,Usd
ROOT=Path(__file__).resolve().parent.parent
ap=argparse.ArgumentParser()
ap.add_argument('--port',type=int,default=8107)
ap.add_argument('--require-live',action='store_true')
args=ap.parse_args()
URL=f'http://127.0.0.1:{args.port}'
def fetch(path):
    with urllib.request.urlopen(URL+path,timeout=20) as r:return r.read()
def get(path):return json.loads(fetch(path))
cat=get('/api/catalog')
assert cat['meshCount']==12477 and len(cat['windows'])==265
a=get('/api/plan?budget=80')
b=get('/api/plan?budget=25')
c=get('/api/plan?scope=SE&level=Level_03&budget=25')
assert len(a['rows'])==88 and len(b['rows'])==27 and c['eligible']==33
identity={r['tag']:r for r in a['rows']}
assert a['metrics']['summerCheck']>b['metrics']['summerCheck']
assert get('/api/plan?budget=0')['rows']==[]
try:
    r=get('/api/live?tag=2505017')
    assert r['bytes']>0 and r['tag'] in identity and r['guid']==identity[r['tag']]['guid']
    live=f"{r['bytes']} response bytes"
except HTTPError as e:
    if args.require_live or e.code!=503:raise
    live='offline (503 as designed)'
csv_data=list(csv.DictReader(io.StringIO(fetch('/api/download?budget=80&format=csv').decode('utf-8-sig'))))
assert len(csv_data)==88 and {r['revit_tag'] for r in csv_data}==identity.keys()
layer=Sdf.Layer.CreateAnonymous('test.usda')
assert layer.ImportFromString(fetch('/api/download?budget=80&format=usd').decode())
model=Usd.Stage.Open(str(ROOT/'geometry'/'Nordic-Concrete.usdc'))
stage=Usd.Stage.Open(layer)
for p in stage.GetDefaultPrim().GetChildren():
    tag=p.GetAttribute('facade:sourceRevitTag').Get()
    assert p.GetAttribute('facade:sourceIfcGuid').Get()==identity[tag]['guid']
    assert model.GetPrimAtPath(p.GetRelationship('facade:sourceWindow').GetTargets()[0])
assert b'Nordic' in fetch('/')
assert fetch('/nordic.glb')[:4]==b'glTF'
print('WEB_PASS',len(a['rows']),len(b['rows']),c['eligible'],live)
