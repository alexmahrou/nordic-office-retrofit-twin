"""Build an attributed local, point-centered context layer from Overture GeoJSON."""
import collections,json,math
from pathlib import Path
from shapely.geometry import Point,shape,box
from shapely.ops import transform
from shapely import make_valid
D=Path(__file__).resolve().parent
anchor=(25.09493,60.47472)
lon,lat=anchor
km=(111320*math.cos(math.radians(lat)),111190)
clip=box(-1150,-1440,1300,2350)
def project(x,y,*_):return (x-lon)*km[0],(y-lat)*-km[1]
def geom(f):
    a=transform(project,shape(f['geometry']))
    if not a.is_valid:a=make_valid(a)
    return a.intersection(clip)
def dig(name):
    return json.loads((D/('area-'+name+'.geojson')).read_text(encoding='utf-8-sig'))['features']
def parts(g,kind):
    if g.is_empty:return
    if g.geom_type==kind:yield g
    elif hasattr(g,'geoms'):
        for h in g.geoms:yield from parts(h,kind)
def pts(coords):return [[round(x,2),round(y,2)] for x,y in coords]
def poly(p):return [pts(p.exterior.coords),*[pts(r.coords) for r in p.interiors if len(r.coords)>3]]
def ns(p):return (p.get('names') or {}).get('primary')
def src(p):return sorted({s['dataset'] for s in p.get('sources',[]) if s.get('dataset')})
def pos(n):return isinstance(n,(int,float)) and math.isfinite(n) and n>0
models=[];roads=[];water=[];land=[];stats=collections.Counter()
for f in dig('overture'):
    p=f['properties']
    if p.get('is_underground'):continue
    h,z=p.get('height'),p.get('num_floors')
    k=p.get('class') or p.get('subtype') or 'building'
    for g in parts(geom(f),'Polygon'):
        if g.area<3:continue
        c=g.representative_point()
        if pos(h): ht,how=h,'Overture height'
        elif pos(z):ht,how=z*3.1,'Estimated (mapped floors × 3.1 m)'
        else:ht,how=(3.7 if g.area<52 else 6.4 if g.area<310 else 9.5),'Estimated (display only)'
        if not 0.5<=ht<=160:continue
        models.append(dict(id=f['id'],rings=poly(g),c=[round(c.x,2),round(c.y,2)],area=round(g.area,1),height=round(ht,2),how=how,kind=k,name=ns(p),sources=src(p)))
        stats[how]+=1
for f in dig('roads'):
    p=f['properties'];m=p.get('subtype');k=p.get('class') or 'other'
    if m not in ('road','rail') or p.get('is_underground') or k in ('steps','footway','path','bridleway','cycleway','pedestrian','unknown'):continue
    for g in parts(geom(f),'LineString'):
        if g.length<3:continue
        width={'motorway':13,'trunk':11,'primary':9,'secondary':7.5,'tertiary':6,'residential':4.6,'service':3.1}.get(k,3.9)
        roads.append(dict(line=pts(g.coords),width=width,name=ns(p),kind=k,mode=m))
for key,group in [('water',water),('green',land)]:
    for f in dig(key):
        p=f['properties'];t=p.get('subtype') or p.get('class') or key
        if key=='green' and t not in ('trees','grass','shrub','shrubland','forest','wetland'):continue
        g=geom(f).simplify(1.7,preserve_topology=True)
        for q in parts(g,'Polygon'):
            if q.area<(300 if key=='green' else 40):continue
            group.append(dict(rings=poly(q),name=ns(p),kind=t,area=round(q.area,1)))
release='2026-11-18.0'
data=dict(anchor=anchor,release=release,buildings=models,roads=roads,water=water,land=land,stats=stats)
(D/'district.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print(len(models),len(roads),len(water),len(land),stats,'nearest',[(x['kind'],x['c'],x['height']) for x in sorted(models,key=lambda x:math.hypot(*x['c']))[:6]])
