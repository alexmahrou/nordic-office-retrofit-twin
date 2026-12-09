"""Export the mapped city massing as a metric Z-up OpenUSD stage."""
import collections,json,math
from pathlib import Path
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, Vt
from shapely import constrained_delaunay_triangles, Polygon
D=Path(__file__).resolve().parent
src=json.loads((D/'district.json').read_text(encoding='utf-8'))
output=D/'Jarvenpaa-District.usdc'
temp=D/'Jarvenpaa-District.pending.usdc'
if temp.exists():temp.unlink()
s=Usd.Stage.CreateNew(str(temp));UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(s,1.)
root=UsdGeom.Xform.Define(s,'/Jarvenpaa');s.SetDefaultPrim(root.GetPrim())
s.GetRootLayer().customLayerData={'source':'Overture Maps '+src['release']+'; OpenStreetMap © contributors; Microsoft ML Buildings; Esri Community Maps; ESA WorldCover',
  'position':'Local approximate ENU in meters. Pin is a weather reference, not model registration.',
  'longitude':float(src['anchor'][0]),'latitude':float(src['anchor'][1])}
root.GetPrim().SetDocumentation('Mapped footprints and point-centered metric massing. Terrain, non-source heights, and visualization are illustrative.')
def mesh(path,faces,color):
    pts=[];index={};counts=[];ids=[]
    for shape in faces:
        counts.append(len(shape))
        for p in shape:
            p=tuple(p)
            if p not in index:index[p]=len(pts);pts.append(Gf.Vec3f(*p))
            ids.append(index[p])
    m=UsdGeom.Mesh.Define(s,path)
    m.CreatePointsAttr(Vt.Vec3fArray(pts));m.CreateFaceVertexCountsAttr(counts);m.CreateFaceVertexIndicesAttr(ids)
    m.CreateSubdivisionSchemeAttr('none');m.CreateDoubleSidedAttr(True);m.CreateDisplayColorPrimvar().Set([Gf.Vec3f(*color)])
    return m.GetPrim()
def cap(rings,h):
    q=Polygon(rings[0],rings[1:])
    return [[(x,-y,h) for x,y in list(t.exterior.coords)[:-1]] for t in constrained_delaunay_triangles(q).geoms if t.area>1e-6]
def block(rings,h):
    result=cap(rings,h)
    for ring in rings:
        for (x,y),(a,b) in zip(ring[:-1],ring[1:]):
            if x!=a or y!=b:result.append([(x,-y,0),(a,-b,0),(a,-b,h),(x,-y,h)])
    return result
def ribbon(line,w,h):
    result=[]
    for (x,y),(a,b) in zip(line[:-1],line[1:]):
        d=math.hypot(a-x,b-y)
        if d<=1e-6:continue
        u,v=-(b-y)*w/(2*d),(a-x)*w/(2*d)
        result.append([(x+u,-(y+v),h),(a+u,-(b+v),h),(a-u,-(b-v),h),(x-u,-(y-v),h)])
    return result
seen=collections.Counter()
for i,b in enumerate(src['buildings']):
    color=(.32,.44,.44) if b['kind']=='industrial' else (.51,.57,.58)
    p=mesh('/Jarvenpaa/Buildings/b_'+b['id'].replace('-','_')+'_'+str(seen[b['id']]),block(b['rings'],b['height']),color)
    seen[b['id']]+=1
    p.SetDisplayName(b['name'] or b['kind'])
    for k,v in (('overtureId',b['id']),('heightProvenance',b['how']),('source',', '.join(b['sources']))):
        p.CreateAttribute('district:'+k,Sdf.ValueTypeNames.String,custom=True).Set(v)
    p.CreateAttribute('district:heightMeters',Sdf.ValueTypeNames.Double,custom=True).Set(float(b['height']))
for key,y,c in [('water',.14,(.034,.27,.39)),('land',.06,(.055,.21,.153))]:
    faces=[q for r in src[key] for q in cap(r['rings'],y)]
    if faces:mesh('/Jarvenpaa/'+key,faces,c)
for key,y,c in [('road',.24,(.20,.26,.29)),('rail',.32,(.64,.37,.17))]:
    faces=[q for r in src['roads'] if r['mode']==key for q in ribbon(r['line'],r['width'],y)]
    if faces:mesh('/Jarvenpaa/'+key,faces,c)
mesh('/Jarvenpaa/ground',[[(-4400,-4400,-.3),(4400,-4400,-.3),(4400,4400,-.3),(-4400,4400,-.3)]],(.12,.20,.19))
pin=UsdGeom.Cylinder.Define(s,'/Jarvenpaa/WeatherReference')
pin.CreateAxisAttr('Z');pin.CreateHeightAttr(96);pin.CreateRadiusAttr(7)
pin.AddTranslateOp().Set(Gf.Vec3d(0,0,48));pin.CreateDisplayColorPrimvar().Set([Gf.Vec3f(.92,.59,.24)])
sun=UsdLux.DistantLight.Define(s,'/Jarvenpaa/Sun');sun.CreateIntensityAttr(2200);sun.AddRotateXYZOp().Set(Gf.Vec3f(34,-43,22))
cam=UsdGeom.Camera.Define(s,'/Jarvenpaa/Aerial')
cam.MakeMatrixXform().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(935,-1470,1040),Gf.Vec3d(-60,-510,0),Gf.Vec3d(0,0,1)).GetInverse())
cam.CreateFocalLengthAttr(29.0);cam.CreateClippingRangeAttr(Gf.Vec2f(2,9000))
s.GetRootLayer().Save();s=None
q=Usd.Stage.Open(str(temp));assert len(q.GetPrimAtPath('/Jarvenpaa/Buildings').GetChildren())==len(src['buildings']);q=None
temp.replace(output)
print('DISTRICT_USD_PASS',len(src['buildings']),output.stat().st_size)
