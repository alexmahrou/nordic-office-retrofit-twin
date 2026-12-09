
import json, numpy as np, collections
from pathlib import Path
from pxr import Usd, UsdGeom
import ifcopenshell, ifcopenshell.util.element as E, ifcopenshell.util.placement as P
R=Path(__file__).resolve().parent.parent
s=Usd.Stage.Open(str(R/'geometry'/'Nordic-Concrete.usdc'))
m=ifcopenshell.open(str(R/'sources'/'ARK_NordicLCA_Office_Concrete_BuildingPermit_Revit.ifc'))
north=next(c.TrueNorth.DirectionRatios for c in m.by_type('IfcGeometricRepresentationContext',include_subtypes=False) if c.TrueNorth)
print('NORTH',north)
a=[]
for o in m.by_type('IfcWindow'):
 if not o.FillsVoids: continue
 opening=o.FillsVoids[0].RelatingOpeningElement
 if not opening.VoidsElements: continue
 host=opening.VoidsElements[0].RelatingBuildingElement
 p='/NordicOffice/IfcWindow/g_'+o.GlobalId.encode().hex()
 mesh=UsdGeom.Mesh(s.GetPrimAtPath(p))
 if not mesh: continue
 ps=np.asarray(mesh.GetPointsAttr().Get(),dtype=float)
 _,ds,vh=np.linalg.svd(ps[:,:2]-ps[:,:2].mean(0),full_matrices=False)
 u=vh[0]; u*=1 if u[0]>0 or (abs(u[0])<1e-6 and u[1]>0) else -1
 n=np.array([u[1],-u[0]])
 # Facing sign by the host's interior side, using model interior center for perimeter candidates.
 if (ps[:,:2].mean(0)-[42,26])@n<0: n=-n
 xx=ps[:,:2]@u; yy=ps[:,:2]@n; z=ps[:,2]
 width=float(np.ptp(xx));height=float(np.ptp(z)); q=E.get_pset(host,'Pset_WallCommon','IsExternal')
 if q is not True or ds[1]>.50*ds[0] or width<.5 or height<.55: continue
 origin=float((max(xx)+min(xx))/2)*u+(max(yy)+.03)*n
 a.append(dict(tag=str(o.Tag),guid=o.GlobalId,title=o.Name,level=mesh.GetPrim().GetAttribute('nordic:storey').Get(),p=p,host=host.GlobalId,
  u=u.tolist(),n=n.tolist(),orig=[*origin,float(min(z))],w=width,h=height,az=float((np.degrees(np.arctan2(n[0],n[1]))+360)%360)))
print('total',len(a),'azs',collections.Counter((round(q['az']/5)*5,q['level']) for q in a))
(R/'facade'/'exterior.json').write_text(json.dumps(dict(north=list(north),windows=a),indent=1),encoding='utf-8')
