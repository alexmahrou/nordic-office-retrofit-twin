"""Local Nordic Retrofit browser workstation; no public listener or Autodesk credentials in browser."""
import argparse,csv,functools,io,json,math,mimetypes,re,shutil,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlsplit,urlencode,unquote
from urllib.request import build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from pxr import Gf, Sdf, Usd, UsdGeom, Vt
D=Path(__file__).resolve().parent
R=D.parent
sys.path.insert(0,str(R/'facade'))
from optimize_building import solve
from replay import run as replay_day
from timeseries import SeasonStudy
catalog=json.loads((R/'facade'/'building-catalog.json').read_text(encoding='utf8'))
windows={w['tag']:w for w in catalog['windows']}
season_study=SeasonStudy(windows)
public=[{k:v for k,v in w.items() if k not in ('options','base')} for w in windows.values()]
src_bytes=(R/'geometry'/'Nordic-Concrete.usdc').stat().st_size
src=json.loads((R/'geometry'/'Nordic-Concrete.json').read_text(encoding='utf8'))['summary']
suffix='http://127.0.0.1:8103'
with open(R/'facade'/'era5-2024.json',encoding='utf-8-sig') as f:
    weather=json.load(f)['hourly']
replay={t:v for t,v in zip(weather['time'],weather['direct_normal_irradiance']) if t.startswith('2024-06-21')}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
opener=build_opener(ProxyHandler({}),NoRedirect())

def panels(w,o):
    half=w['w']/2; h=w['h']; depth=o['depth']
    if o['mode']=='top':
        hh=h+.1;end=hh-depth*math.tan(math.radians(o['tilt'])); w0=half+.06
        planes=[[(-w0,0,hh),(w0,0,hh),(w0,depth,end),(-w0,depth,end)]]
    else:
        planes=[]
        for sign in ((-1,1) if o['mode']=='both' else (-1,) if o['mode']=='left' else (1,)):
            k=sign*(half+.025)
            planes.append([(k,0,0),(k,depth,0),(k,depth,h+.1),(k,0,h+.1)])
    p=w['orig'];u=w['u'];n=w['n']
    return [[[p[0]+u[0]*a+n[0]*b,p[1]+u[1]*a+n[1]*b,p[2]+c] for a,b,c in q] for q in planes]

@functools.lru_cache(maxsize=80)
def scenario(budget,winter,scope,level):
    ws=[w for w in windows.values() if (scope=='All' or w['aspect']==scope) and (level=='All' or w['level']==level)]
    total={k:sum(w['base'][k] for w in ws) for k in catalog['total']}
    out=solve(dict(windows=ws,total=total),budget,winter)
    rows=[]
    for item in sorted(out['rows'],key=lambda r:r['opt']['summerCheck'],reverse=True):
        w,o=item['win'],item['opt']
        rows.append(dict(tag=w['tag'],guid=w['guid'],scope=w['aspect'],level=w['level'],sourcePath=w['p'],
                         name=o['name'],depth=o['depth'],tilt=o['tilt'],area=o['area'],summer=o['summerCheck'],
                         winter=o['winterCheck'],panels=panels(w,o)))
    return dict(budget=budget,winterLimit=winter,scope=scope,level=level, eligible=len(ws),total=total,metrics=out['metrics'],rows=rows)

def shade_csv(plan):
    b=io.StringIO()
    a=csv.writer(b)
    a.writerow(('revit_tag','ifc_guid','facade','level','option','depth_m','tilt_deg','panel_m2','2024_summer_direct_kwh_blocked','2024_winter_direct_kwh_blocked','depth_in','panel_sq_ft','2024_summer_direct_kbtu_blocked','2024_winter_direct_kbtu_blocked'))
    for r in plan['rows']:
        a.writerow([r[k] for k in ('tag','guid','scope','level','name','depth','tilt')]+[round(r[k],3) for k in ('area','summer','winter')]+[round(r['depth']*39.3700787402,3),round(r['area']*10.7639104167,3),round(r['summer']*3.412141633,3),round(r['winter']*3.412141633,3)])
    return b.getvalue().encode('utf-8-sig')

def shade_usd(plan):
    layer=Sdf.Layer.CreateAnonymous('.usda')
    st=Usd.Stage.Open(layer);UsdGeom.SetStageMetersPerUnit(st,1.);UsdGeom.SetStageUpAxis(st,UsdGeom.Tokens.z)
    top=UsdGeom.Xform.Define(st,'/FacadeProposal');st.SetDefaultPrim(top.GetPrim())
    layer.customLayerData={'study':json.dumps({k:plan[k] for k in ('budget','winterLimit','scope','level','eligible')})}
    top.GetPrim().SetDocumentation('Overlay for Nordic-Concrete.usdc. Generated from the local Nordic Retrofit workflow.')
    for r in plan['rows']:
        for i, q in enumerate(r['panels']):
            m=UsdGeom.Mesh.Define(st,f"/FacadeProposal/w_{r['tag']}_{i}")
            m.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(*x) for x in q]));m.CreateFaceVertexCountsAttr([4]);m.CreateFaceVertexIndicesAttr([0,1,2,3])
            m.CreateDoubleSidedAttr(True);m.CreateSubdivisionSchemeAttr('none')
            m.CreateDisplayColorPrimvar().Set([Gf.Vec3f(.88,.38,.15)])
            p=m.GetPrim()
            p.CreateAttribute('facade:sourceRevitTag',Sdf.ValueTypeNames.String,custom=True).Set(r['tag'])
            p.CreateAttribute('facade:sourceIfcGuid',Sdf.ValueTypeNames.String,custom=True).Set(r['guid'])
            p.CreateRelationship('facade:sourceWindow',custom=True).AddTarget(r['sourcePath'])
    return layer.ExportToString().encode()

class Handler(BaseHTTPRequestHandler):
    def finish_headers(self,typ,size,name=None):
        self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(size))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'sha256-Z+ewBd/eG9YlDI/4bgfL1RhszQHsO07j++3eQPZTKoo='; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Cache-Control','no-store' if typ.startswith('application/json') else 'no-cache')
        if name:self.send_header('Content-Disposition','attachment; filename="'+name+'"')
        self.end_headers()
    def payload(self,data,typ='application/json; charset=utf-8',status=200,name=None):
        if not isinstance(data,bytes):data=json.dumps(data,separators=(',',':'),allow_nan=False).encode()
        self.send_response(status);self.finish_headers(typ,len(data),name);self.wfile.write(data)
    def file(self,p,typ):
        if not p.is_file():return self.payload(dict(error='Not found'),status=404)
        self.send_response(200);self.finish_headers(typ,p.stat().st_size)
        with p.open('rb') as f:shutil.copyfileobj(f,self.wfile)
    def do_GET(self):
        try:
            return self.route()
        except (BrokenPipeError,ConnectionResetError):return
        except (KeyError,ValueError,OverflowError):
            return self.payload(dict(error='Invalid request'),status=400)
    def route(self):
        port=self.server.server_port
        if self.headers.get('Host') not in (f'127.0.0.1:{port}',f'localhost:{port}'):
            return self.payload(dict(error='Local access only'),status=403)
        if self.path.startswith('/api/') and self.headers.get('Sec-Fetch-Site') in ('cross-site','same-site'):
            return self.payload(dict(error='Same-origin access only'),status=403)
        u=urlsplit(self.path)
        q={k:v[0] for k,v in parse_qs(u.query,max_num_fields=9).items()}
        if u.path in ('/','/app.js','/app.css','/nordic.glb','/favicon.svg','/sky.js','/world.geojson','/district.js','/solar-chart.js','/reel.js','/trees.js','/district.json','/Jarvenpaa-District.usdc'):
            f=D/('index.html' if u.path=='/' else u.path[1:])
            return self.file(f,'model/gltf-binary' if f.suffix=='.glb' else 'application/octet-stream' if f.suffix=='.usdc' else 'application/geo+json' if f.suffix=='.geojson' else 'text/javascript; charset=utf-8' if f.suffix=='.js' else mimetypes.guess_type(f.name)[0] or 'application/octet-stream')
        if u.path.startswith('/three/'):
            base=(D/'node_modules'/'three').resolve()
            f=(base/unquote(u.path[7:])).resolve()
            if f.is_relative_to(base) and f.suffix=='.js':return self.file(f,'text/javascript; charset=utf-8')
        if u.path=='/api/catalog':
            return self.payload(dict(windows=public,aspects=catalog['aspects'],sun=catalog['previewSun'],replay=replay,usdBytes=src_bytes,meshCount=src['elements'],triangles=src['triangles']))
        if u.path=='/api/live':
            w=windows[q['tag']]
            url=suffix+'/api/element?'+urlencode(dict(tag=w['tag'],guid=w['guid'],variant='concrete'))
            try:
                with opener.open(url,timeout=14) as response:r=json.loads(response.read(262144))
                e=r.get('element') or {}
                if not (r.get('source')=='live Autodesk AEC GraphQL' and r.get('geometryIdentityVerified') is True and e.get('ifcGuid')==w['guid'] and str(e.get('nativeTag'))==w['tag']):raise ValueError('Identity mismatch')
                return self.payload(dict(tag=w['tag'],guid=w['guid'],name=e['name'],properties=e['properties'],bytes=r['graphQlBytes'],revision=r['revision']))
            except (KeyError,TypeError,HTTPError,URLError,OSError,ValueError):
                return self.payload(dict(error='Live Autodesk record unavailable. Local geometry and scenarios still work.'),status=503)
        if u.path in ('/api/plan','/api/download','/api/replay','/api/timeseries'):
            if 'budgetSqFt' in q and 'budget' in q:raise ValueError()
            if 'budgetSqFt' in q:
                feet=int(q['budgetSqFt'])
                if not 0<=feet<=3444:raise ValueError()
                budget={269:25,861:80,1722:160}.get(feet,feet*0.09290304)
            else:budget=int(q.get('budget','80'))
            winter=int(q.get('winter','20'));scope=q.get('scope','All');level=q.get('level','All')
            if not 0<=budget<=320 or not 0<=winter<=60 or scope not in ('All','NW','SE','SW','NE') or level not in ('All','Level_01','Level_02','Level_03','Level_04'):raise ValueError()
            a=scenario(budget,winter,scope,level)
            if u.path=='/api/plan':return self.payload(a)
            if u.path=='/api/replay':return self.payload(replay_day(q.get('date','2024-06-21'),a,windows))
            if u.path=='/api/timeseries':return self.payload(season_study.run(q.get('season','summer'),a))
            if q.get('format')=='csv':return self.payload(shade_csv(a),'text/csv; charset=utf-8',name='nordic-window-schedule.csv')
            if q.get('format')=='usd':return self.payload(shade_usd(a),'text/plain; charset=utf-8',name='nordic-retrofit.usda')
            raise ValueError()
        return self.payload(dict(error='Not found'),status=404)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--port',default=8107,type=int)
    srv=ThreadingHTTPServer(('127.0.0.1',ap.parse_args().port),Handler)
    print(f'Nordic Retrofit Studio at http://127.0.0.1:{srv.server_port}/',flush=True)
    srv.serve_forever()
