
"""Local, read-only AEC identity bridge for the Nordic office architecture."""
import json,math,os,re,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from urllib.error import URLError
ROOT=Path(__file__).resolve().parent
from aps_oauth import NativeToken
from aps_transport import request_graphql
REVISION=1
NAMES={v:f'ARK_NordicLCA_Office_{v.title()}_BuildingPermit.rvt' for v in ('concrete','timber')}
GUID=re.compile(r'[0-3][0-9A-Za-z_$]{21}')
TAG=re.compile(r'[1-9][0-9]{0,9}')
EXTERN=re.compile(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}-[0-9a-fA-F]{8}')
LIST='''query NordicModel($p: ID!){elementGroupsByProject(projectId:$p,pagination:{limit:100}){pagination{cursor} results{id name version{versionNumber}}}}'''
LOOKUP='''query NordicExact($g: ID!, $v: Int!, $f: ElementFilterInput!){
 elementsByElementGroupAtVersion(elementGroupId:$g,versionNumber:$v,filter:$f,pagination:{limit:2}){
  pagination{cursor}
  results{id name alternativeIdentifiers{revitElementId externalElementId}
    properties(filter:{names:["Revit Category Type Id","Category","IFC GUID","IfcGUID","Ifc Guid","Area","Length","Volume","Mark","Element Context"]},pagination:{limit:12}){
      results{name value definition{units{name}}}
    }
  }
 }
}'''
class Offline(Exception): pass
class Unknown(Exception): pass
class Conflict(Exception): pass
def actual(fn,field,vars):
 payload,n,ms=request_graphql(fn,vars,TOKEN.access())
 if payload.get('errors'):
  raise Offline()
 g=(payload.get('data') or {}).get(field)
 if not isinstance(g,dict): raise Offline()
 return g,n,ms

lock=threading.Lock()
model_cache={}
def group(variant):
 with lock:
  if variant in model_cache:return model_cache[variant]
  d,_,_=actual(LIST,'elementGroupsByProject',{'p':PROJECT})
  if (d.get('pagination') or {}).get('cursor'):raise Offline()
  matches=[r for r in d.get('results',[]) if r.get('name')==NAMES[variant]]
  if not matches:raise Unknown('The exact source RVT is not yet indexed.')
  if len(matches)!=1 or (matches[0].get('version') or {}).get('versionNumber',0)<REVISION:raise Conflict('Cannot identify the published revision.')
  model_cache[variant]=matches[0]['id']
  return model_cache[variant]

def evidence(variant,guid,tag):
 if guid is None:return None
 try:
  path=ROOT/f'{variant}-evidence.json'
  payload=json.loads(path.read_text(encoding='utf-8-sig'))
  rec=payload['elements'].get(guid)
 except (OSError,ValueError,KeyError,AttributeError):raise Offline('Source IFC evidence is unavailable.') from None
 if not isinstance(rec,dict) or str(rec.get('tag'))!=tag:raise Unknown('The source IFC GUID and native tag do not match a verified source record.')
 return rec

def corroborate(rec, guid, properties):
 if rec is None:return None
 for name in ('IFC GUID','IfcGUID','Ifc Guid'):
  pv=properties.get(name)
  if not pv or not pv.get('value'):continue
  if str(pv['value'])!=guid:raise Conflict('IFC GUID disagrees with the indexed native property.')
  return {'kind':'native IFC GUID','field':name,'source':guid,'live':guid}
 for q, units in [('Length',('meters','metres','meter','metre','m')),
                   ('Area',('square meters','square metres','square meter','square metre','m²')),
                   ('Volume',('cubic meters','cubic metres','cubic meter','cubic metre','m³'))]:
  item=properties.get(q)
  if not item:continue
  unit=(((item.get('definition') or {}).get('units') or {}).get('name') or '').casefold()
  val=item.get('value')
  if not isinstance(val,(float,int)) or unit not in units or not math.isfinite(val) or val<=0:continue
  for k,expected in (rec.get('measurements') or {}).items():
   if str(k).casefold() not in {
    'length':{'length','qto_wallbasequantities.length','geometry.length'},
    'area':{'netsidearea','netarea','geometry.netsidearea'},
    'volume':{'netvolume','geometry.netvolume'},
   }[q.casefold()] or not isinstance(expected,(float,int)) or not math.isfinite(expected) or expected<=0:continue
   tol={'Length':.025,'Area':.05,'Volume':.05}[q]
   if math.isclose(expected,val,rel_tol=.007,abs_tol=tol):
    return {'kind':'source IFC quantity','field':q,'sourceField':k,'source':expected,'live':val,'unit':unit}
 # Autodesk exporter packs Revit UniqueId via XOR; source GUID equality is independently
 # verified by generating compressed IFC GUID using the published algorithm when appropriate.
 ext=rec.get('_native_uid')
 if ext:
  guid_comp=guid_from_native(ext)
  if guid_comp==guid:return {'kind':'IFC export GUID from native UniqueId','source':guid,'live':guid_comp}
 raise Conflict('The native tag matches, but no source GUID or quantity corroboration passed.')

def guid_from_native(ext):
 if not EXTERN.fullmatch(ext):return None
 head,eid=ext.rsplit('-',1)
 value=int(head.replace('-',''),16)^int(eid,16)
 alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$'
 return ''.join(alphabet[(value>>shift)&63] for shift in range(126,-1,-6))

def lookup(variant,tag,guid):
 g=group(variant)
 d,n,ms=actual(LOOKUP,'elementsByElementGroupAtVersion',{'g':g,'v':REVISION,'f':{'revitElementId':[tag]}})
 rows=d.get('results')
 if not isinstance(rows,list):raise Offline()
 if not rows:raise Unknown('No native element in this model revision has that ID.')
 if len(rows)!=1 or (d.get('pagination') or {}).get('cursor'):raise Conflict('Native ID did not uniquely resolve.')
 row=rows[0]; ids=row.get('alternativeIdentifiers') or {}; ext=ids.get('externalElementId')
 if ids.get('revitElementId')!=tag or not isinstance(ext,str) or not EXTERN.fullmatch(ext) or not row.get('id'):raise Conflict('Autodesk did not return the exact native identifiers.')
 props={p['name']:p for p in (row.get('properties') or {}).get('results',[])}
 rec=evidence(variant,guid,tag)
 if rec is not None:rec={**rec,'_native_uid':ext}
 identity=corroborate(rec,guid,props)
 return {'source':'live Autodesk AEC GraphQL','model':NAMES[variant],'revision':REVISION,
        'graphQlBytes':n,'graphQlMs':ms,'geometryIdentityVerified':identity is not None,'evidence':identity,
        'element':{'id':row['id'],'name':row.get('name'),'nativeTag':tag,'externalId':ext,'ifcGuid':guid,
          'properties':{k:{'value':v.get('value'),'unit':((v.get('definition') or {}).get('units') or {}).get('name')} for k,v in props.items()}}}

class Handler(BaseHTTPRequestHandler):
 def log_message(self,*_):pass
 def send_json(self,status,obj):
  b=json.dumps(obj,ensure_ascii=False,allow_nan=False).encode('utf-8')
  self.send_response(status)
  self.send_header('Content-Type','application/json; charset=utf-8')
  self.send_header('Content-Length',str(len(b)))
  self.send_header('Cache-Control','no-store')
  self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('X-Frame-Options','DENY')
  self.end_headers()
  self.wfile.write(b)
 def do_GET(self):
  if self.headers.get('Host') not in ('127.0.0.1:8103','localhost:8103'):return self.send_json(400,{'error':'Loopback host only.'})
  if self.headers.get('Origin') or self.headers.get('Sec-Fetch-Site') in ('cross-site','same-site'):return self.send_json(403,{'error':'Same-origin only.'})
  url=urlsplit(self.path)
  if url.path=='/health':return self.send_json(200,{'state':'configured','mock':False,'source':'live Autodesk AEC GraphQL','revision':REVISION})
  if url.path!='/api/element':return self.send_json(404,{'error':'Unknown route.'})
  try:
   keys=parse_qs(url.query,keep_blank_values=True,max_num_fields=3,strict_parsing=True)
   if set(keys)-{'variant','tag','guid'} or any(len(x)!=1 for x in keys.values()):raise ValueError()
   variant=keys.get('variant',['concrete'])[0]
   tag=keys.get('tag',[''])[0]
   guid=keys.get('guid',[None])[0]
   if variant not in NAMES or not TAG.fullmatch(tag) or (guid is not None and not GUID.fullmatch(guid)):raise ValueError()
  except ValueError:return self.send_json(400,{'error':'Choose a model, numeric native tag and optional IFC GUID.'})
  try:return self.send_json(200,lookup(variant,tag,guid))
  except Unknown as e:return self.send_json(404,{'error':str(e),'mock':False})
  except Conflict as e:return self.send_json(409,{'error':str(e),'mock':False})
  except (Offline,OSError,URLError,ValueError,RuntimeError):return self.send_json(502,{'error':'No verified live result. Autodesk or source evidence is unavailable.','mock':False})

if __name__=='__main__':
 PROJECT=os.environ.get('NORDIC_APS_PROJECT_ID','')
 APP=os.environ.get('NORDIC_APS_CLIENT_ID','')
 try:
  REVISION=int(os.environ['NORDIC_APS_MODEL_REVISION'])
  if REVISION<1 or not PROJECT or not APP:raise ValueError()
 except (ValueError,KeyError):
  raise SystemExit('Configure NORDIC_APS_CLIENT_ID, NORDIC_APS_PROJECT_ID, and NORDIC_APS_MODEL_REVISION.')
 TOKEN=NativeToken(APP)
 group('concrete')
 server=ThreadingHTTPServer(('127.0.0.1',8103),Handler)
 print('Nordic live identity bridge ready on 127.0.0.1:8103.',flush=True)
 server.serve_forever()
