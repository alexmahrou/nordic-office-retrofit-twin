"""Export the complete native USD geometry for the loopback WebGL client."""
from pathlib import Path
import collections,json,struct,time
import numpy as np
from pxr import Usd,UsdGeom
D=Path(__file__).resolve().parent
root=D.parent
s=Usd.Stage.Open(str(root/'geometry'/'Nordic-Concrete.usdc'))
windows={w['p']:w['tag'] for w in json.loads((root/'facade'/'building-catalog.json').read_text())['windows']}
groups=collections.defaultdict(list)
n=0
for p in s.Traverse():
    if not p.IsA(UsdGeom.Mesh):continue
    m=UsdGeom.Mesh(p)
    x=np.asarray(m.GetPointsAttr().Get(),dtype=np.float32)
    f=np.asarray(m.GetFaceVertexIndicesAttr().Get(),dtype=np.uint32).reshape(-1,3)
    cls=p.GetAttribute('nordic:ifcClass').Get()
    if cls is None:continue
    tag=windows.get(str(p.GetPath()))
    key='w_'+tag if tag else cls
    # ENU from USD to Three/glTF's Y-up: (east,up,-north), preserving winding.
    x=x[:,[0,2,1]].copy();x[:,2]*=-1
    groups[key].append((x,f))
    n+=1
colors={'IfcWall':(.57,.65,.71),'IfcWallStandardCase':(.56,.64,.7),'IfcSlab':(.41,.48,.56),'IfcRoof':(.48,.57,.66),
'IfcDoor':(.31,.32,.34),'IfcColumn':(.54,.60,.66),'IfcMember':(.39,.48,.54),'IfcCurtainWall':(.26,.37,.45),
'IfcPlate':(.42,.55,.62),'IfcCovering':(.65,.69,.70),'IfcBeam':(.53,.62,.68),'IfcRailing':(.31,.45,.52),
'window':(.20,.58,.73)}
binary=bytearray(); views=[]; accessors=[]; meshes=[]; nodes=[]; materials=[]; mat={}
def add(data,target,typ):
    off=len(binary); b=data.tobytes()
    binary.extend(b)
    views.append(dict(buffer=0,byteOffset=off,byteLength=len(b),target=target))
    info=dict(bufferView=len(views)-1,componentType=5126 if target==34962 else 5125,count=len(data),type=typ)
    if target==34962:info.update(min=data.min(0).tolist(),max=data.max(0).tolist())
    accessors.append(info)
    return len(accessors)-1
triangles=0
for key,parts in groups.items():
    parts_pos=[];parts_ind=[];offset=0
    for v,i in parts:
        parts_pos.append(v);parts_ind.append(i.ravel()+offset);offset+=len(v)
    pos=np.concatenate(parts_pos)
    ind=np.concatenate(parts_ind)
    triangles+=len(ind)//3
    cl='window' if key.startswith('w_') else key
    if cl not in mat:
        mat[cl]=len(materials)
        materials.append(dict(name=cl,doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[*colors.get(cl,(.48,.52,.56)),1],roughnessFactor=.72,metallicFactor=.07)))
    meshes.append(dict(name=key,primitives=[dict(attributes=dict(POSITION=add(pos,34962,'VEC3')),indices=add(ind,34963,'SCALAR'),material=mat[cl])]))
    nodes.append(dict(name=key,mesh=len(meshes)-1))
assert len([k for k in groups if k.startswith('w_')])==len(windows)
g=dict(asset=dict(version='2.0',generator='Nordic Retrofit; converted from BIM4LCA OpenUSD geometry'),scene=0,
       scenes=[dict(nodes=list(range(len(nodes))))],nodes=nodes,meshes=meshes,materials=materials,
       accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(binary))])
j=json.dumps(g,separators=(',',':')).encode()
j+=b' '*((-len(j))%4)
dst=D/'nordic.glb'
tmp=dst.with_suffix('.tmp')
with tmp.open('wb') as out:
    out.write(struct.pack('<III',0x46546c67,2,28+len(j)+len(binary)))
    out.write(struct.pack('<II',len(j),0x4e4f534a));out.write(j)
    out.write(struct.pack('<II',len(binary),0x004e4942));out.write(binary)
tmp.replace(dst)
print(n,triangles,len(windows),dst.stat().st_size)
