"""Resolve window outward normals from the modeled story's floor triangles."""
from pathlib import Path
import collections,json
import numpy as np
from pxr import Usd,UsdGeom
R=Path(__file__).resolve().parent.parent
s=Usd.Stage.Open(str(R/'geometry'/'Nordic-Concrete.usdc'))
data=json.loads((R/'facade'/'exterior.json').read_text(encoding='utf-8-sig'))
floors=collections.defaultdict(list)
for prim in s.GetPrimAtPath('/NordicOffice/IfcSlab').GetChildren():
    if not (prim.GetDisplayName() or '').startswith('Floor:'):continue
    lev=prim.GetAttribute('nordic:storey').Get()
    m=UsdGeom.Mesh(prim)
    vs=np.asarray(m.GetPointsAttr().Get(),dtype=float)
    ts=vs[np.asarray(m.GetFaceVertexIndicesAttr().Get(),dtype=int).reshape((-1,3))]
    floors[lev].extend(ts[np.ptp(ts[:,:,2],axis=1)<.01])
floors={k:np.array(v) for k,v in floors.items()}
def at(tri,point):
    a,b,c=tri[:,0,:2],tri[:,1,:2],tri[:,2,:2]
    det=lambda v,w:v[:,0]*w[:,1]-v[:,1]*w[:,0]
    s,t,g=det(b-a,point-a),det(c-b,point-b),det(a-c,point-c)
    return bool(np.any((np.abs(det(b-a,c-a))>1e-6)&(((s>=-1e-7)&(t>=-1e-7)&(g>=-1e-7))|((s<=1e-7)&(t<=1e-7)&(g<=1e-7)))))
audit=collections.Counter()
fail=[]
for w in data['windows']:
    ps=np.asarray(UsdGeom.Mesh(s.GetPrimAtPath(w['p'])).GetPointsAttr().Get(),dtype=float)
    n=np.array(w['n'])
    u=np.array(w['u'])
    cx=ps[:,:2]@u
    cy=ps[:,:2]@n
    k=(max(cx)+min(cx))/2
    y=(max(cy)+min(cy))/2
    base=k*u+y*n
    slab=floors[w['level']]
    slab=slab[(slab[:,0,2]<w['orig'][2]+.1)&(slab[:,0,2]>w['orig'][2]-1.8)]
    offsets=(.45,.8,1.2)
    sides=[[at(slab,base+sign*m*n) for m in offsets] for sign in (1,-1)]
    left,right=map(sum,sides)
    if (left>0)==(right>0):
        fail.append((w['tag'],w['level'],sides));continue
    if left:
        n=-n
        cy=-cy
    w['n']=n.tolist()
    w['orig']=[*(k*u+(max(cy)+.03)*n),w['orig'][2]]
    w['az']=float((np.degrees(np.arctan2(n[0],n[1]))+360)%360)
    w['outsideEvidence']='interior floor slab on exactly one side of opening'
    audit[(w['level'],round(w['az']/10)*10)]+=1
print('orientation',audit, 'unresolved',len(fail), fail[:10])
if fail: raise SystemExit(1)
(R/'facade'/'oriented-exterior.json').write_text(json.dumps(data,allow_nan=False),encoding='utf-8')
