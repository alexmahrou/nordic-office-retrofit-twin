
"""Generate lookup evidence from official IFC; run with IfcOpenShell environment."""
import hashlib,json,re
from pathlib import Path
import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.unit
ROOT=Path(__file__).resolve().parent
for variant in ('concrete','timber'):
 src=ROOT.parent/'sources'/f'ARK_NordicLCA_Office_{variant.title()}_BuildingPermit_Revit.ifc'
 if not src.is_file():continue
 obj=ifcopenshell.open(str(src))
 scale={k:ifcopenshell.util.unit.calculate_unit_scale(obj,k.upper()+'UNIT') for k in ('length','area','volume')}
 out={}
 for elem in obj.by_type('IfcElement'):
  tag=str(getattr(elem,'Tag',None) or '')
  if not re.fullmatch(r'[1-9][0-9]{0,9}',tag) or not getattr(elem,'GlobalId',None):continue
  guid=elem.GlobalId
  if guid in out:raise ValueError('Duplicate IFC source GUID')
  q={}
  for set_name,val in ifcopenshell.util.element.get_psets(elem,qtos_only=True).items():
   z={'Length':'length','NetSideArea':'area','NetArea':'area','NetVolume':'volume'}
   for k,dim in z.items():
    v=val.get(k)
    if isinstance(v,(int,float)) and not isinstance(v,bool) and v>0:
     if k in q and abs(q[k]-(v*scale[dim]))>1.e-6:raise ValueError('Contradictory duplicate base quantity')
     q[k]=v*scale[dim]
  out[guid]={'tag':tag,'ifcClass':elem.is_a(),'measurements':q}
 root={'source':'Nordic Sustainable Construction BIM4LCA','filename':src.name,'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'elements':out}
 path=ROOT/f'{variant}-evidence.json'
 tmp=path.with_suffix('.json.tmp')
 tmp.write_text(json.dumps(root,ensure_ascii=False,allow_nan=False),encoding='utf-8')
 tmp.replace(path)
 print(variant,len(out),scale,flush=True)
