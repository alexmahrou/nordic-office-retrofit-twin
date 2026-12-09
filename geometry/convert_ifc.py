
"""Convert the licensed publisher's IFC body meshes to selectable OpenUSD prims."""
import argparse, collections, hashlib, json, os, re, time
from pathlib import Path
import ifcopenshell, ifcopenshell.geom, ifcopenshell.util.element, ifcopenshell.util.unit
import numpy as np
from pxr import Usd, UsdGeom, Sdf, Vt, Gf

SOURCE = 'https://www.nordicsustainableconstruction.com/knowledge/2024/august/bim4lca-files'
COLORS = {'IfcWall':(.48,.60,.67),'IfcCurtainWall':(.36,.50,.60),'IfcWindow':(.38,.73,.90),
          'IfcDoor':(.65,.42,.26),'IfcSlab':(.64,.66,.65),'IfcBeam':(.70,.56,.38),
          'IfcRoof':(.30,.37,.43),'IfcStair':(.50,.65,.67),'IfcColumn':(.67,.62,.50),
          'IfcCovering':(.72,.73,.72),'IfcRailing':(.27,.37,.48),
          'IfcBuildingElementProxy':(.67,.58,.46)}

def palettes(e):
    for key, val in COLORS.items():
        if e.is_a(key): return val
    return (.58,.64,.65)

def props(e):
    result = {}
    for pset, fields in ifcopenshell.util.element.get_psets(e, should_inherit=False).items():
        for name, val in fields.items():
            if type(val) not in (str,int,float): continue
            if re.search(r'revit.*id|unique.?id|element.?id|ifc.?guid|asset.?id', name, re.I):
                result[pset+'.'+name]=val
    return result

def base_quantities(e):
    result={}
    for qset,fields in ifcopenshell.util.element.get_psets(e, qtos_only=True,should_inherit=False).items():
        for k,v in fields.items():
            if k=='id' or type(v) not in (int,float): continue
            if k in ('Width','Height','Length','Perimeter','GrossSideArea','NetSideArea','GrossArea','NetArea','GrossVolume','NetVolume'):
                result[k]=v
    return result

def storey(e):
    try:
        level = ifcopenshell.util.element.get_container(e, ifc_class='IfcBuildingStorey')
        return (str(level.Name or ''), str(level.GlobalId)) if level else ('','')
    except (AttributeError,RuntimeError): return ('','')

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(2**20),b''): h.update(block)
    return h.hexdigest()

def convert(source,out,variant,cap=None,target_tag=None,workers=8):
    started=time.monotonic()
    stage=Usd.Stage.CreateNew(str(out))
    root=UsdGeom.Xform.Define(stage,'/NordicOffice')
    stage.SetDefaultPrim(root.GetPrim())
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1.0)
    layer=stage.GetRootLayer()
    layer.documentation=f"BIM4LCA Nordic Office {variant.title()} permit geometry. Nordic Innovation, CC BY-SA 4.0. Source: {SOURCE}"
    model=ifcopenshell.open(str(source))
    picks=[e for e in model.by_type('IfcElement') if not e.is_a('IfcOpeningElement') and getattr(e,'Representation',None)]
    if target_tag:
        picks=[e for e in picks if str(getattr(e,'Tag',None))==target_tag and e.is_a('IfcWall')]
        if len(picks)!=1: raise RuntimeError('Target wall not unique')
    freq=collections.Counter(e.GlobalId for e in picks)
    inventory={}
    counts=collections.Counter()
    summary={'triangles':0,'elements':0}
    settings=ifcopenshell.geom.settings()
    settings.set('use-world-coords',True)
    it=ifcopenshell.geom.iterator(settings,model,min(max((os.cpu_count() or 2)//2,1),workers),include=picks)
    if not it.initialize(): raise RuntimeError("IFC mesh iterator had no drawable elements")
    print(variant,len(picks),'source candidates',flush=True)
    origin=np.array([0.,0.,50.])
    lo=np.full(3,np.inf); hi=np.full(3,-np.inf)
    while True:
        s=it.get()
        e=model.by_id(s.id)
        guid=e.GlobalId
        v=np.asarray(s.geometry.verts,dtype='d').reshape(-1,3)
        f=np.asarray(s.geometry.faces,dtype='int32')
        if origin is None and len(v): origin=np.round(v[0]/100.0)*100.0
        if len(v) and len(f) and len(f)%3==0 and freq[guid]==1 and guid not in inventory:
            v=(v-origin).astype('float32')
            if not np.isfinite(v).all() or f.min()<0 or f.max()>=len(v): raise RuntimeError('Invalid mesh for '+guid)
            low,high=v.min(axis=0),v.max(axis=0)
            lo=np.minimum(lo,low); hi=np.maximum(hi,high)
            cls=e.is_a()
            p='/NordicOffice/'+cls+'/g_'+guid.encode('ascii').hex()
            mesh=UsdGeom.Mesh.Define(stage,p)
            prim=mesh.GetPrim()
            prim.SetDisplayName(str(e.Name or cls))
            mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(v))
            mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(f)//3,3,dtype='int32')))
            mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(f))
            mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
            mesh.CreateDoubleSidedAttr(True)
            mesh.CreateExtentAttr([Gf.Vec3f(*map(float,low)),Gf.Vec3f(*map(float,high))])
            mesh.CreateDisplayColorPrimvar().Set([Gf.Vec3f(*palettes(e))])
            if e.is_a('IfcWindow'): mesh.CreateDisplayOpacityPrimvar().Set([0.54])
            tag=str(getattr(e,'Tag',None) or '')
            level,level_id=storey(e)
            vals={'ifcGuid':guid,'tag':tag,'ifcClass':cls,'name':str(e.Name or ''),'storey':level,'storeyGuid':level_id,'variant':variant}
            for key,val in vals.items():
                prim.CreateAttribute('nordic:'+key,Sdf.ValueTypeNames.String,custom=True).Set(val)
            inventory[guid]={**vals,'primPath':p,'stepId':e.id(),'triangles':len(f)//3,'sourceIdFields':props(e),'baseQuantities':base_quantities(e)}
            counts[cls]+=1
            summary['triangles']+=len(f)//3
            summary['elements']+=1
            if summary['elements'] % 500 == 0: print(variant,summary['elements'],'meshes',summary['triangles'],'triangles',flush=True)
            if cap and summary['elements']>=cap: break
        if not it.next(): break
    if not inventory: raise RuntimeError("No selectable geometry was produced")
    src_bytes=source.stat().st_size
    summary.update({'ifcProductsWithRepresentation':len(picks),'nonuniqueGuidCount':sum(x>1 for x in freq.values()),
                    'variant':variant,'publisher':SOURCE,'license':'CC BY-SA 4.0','ifcName':source.name,
                    'sourceQuantityUnitsToSI':{u:ifcopenshell.util.unit.calculate_unit_scale(model,u) for u in ['LENGTHUNIT','AREAUNIT','VOLUMEUNIT']},'ifcBytes':src_bytes,'ifcSHA256':digest(source),'projectionOriginMeters':origin.tolist(),
                    'boundsMeters':[lo.tolist(),hi.tolist()],'classCounts':dict(counts),'pilot':bool(cap or target_tag),
                    'missingSourceProducts':len(picks)-len(inventory)})
    root.GetPrim().CreateAttribute('nordic:projectionOriginMeters',Sdf.ValueTypeNames.Double3,custom=True).Set(Gf.Vec3d(*map(float,origin)))
    root.GetPrim().CreateAttribute('nordic:variant',Sdf.ValueTypeNames.String,custom=True).Set(variant)
    layer.Save()
    summary['usdBytes']=out.stat().st_size
    summary['seconds']=round(time.monotonic()-started,2)
    with open(out.with_suffix('.json'),'w',encoding='utf-8') as fmanifest:
        json.dump({'summary':summary,'elements':inventory},fmanifest,ensure_ascii=False,separators=(',',':'))
    reloaded=Usd.Stage.Open(str(out))
    expected=summary['elements']
    valid=sum(1 for p in reloaded.Traverse() if p.IsA(UsdGeom.Mesh) and p.GetAttribute('nordic:ifcGuid').Get() in inventory)
    if valid != expected: raise RuntimeError('USD reload identity count mismatch')
    print(json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('ifc',type=Path); ap.add_argument('usdc',type=Path)
    ap.add_argument('--variant',required=True,choices=['concrete','timber']); ap.add_argument('--limit',type=int); ap.add_argument('--target-tag'); ap.add_argument('--workers',type=int,default=8)
    a=ap.parse_args()
    dst=a.usdc.resolve()
    lock=dst.with_suffix('.conversion.lock')
    if dst.with_suffix('.json').exists():
        print('Existing verified manifest; not rebuilding',dst,flush=True)
        raise SystemExit(0)
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:
        print('Another process is already converting',dst,flush=True)
        raise SystemExit(0)
    try:
        os.write(fd,str(os.getpid()).encode())
        os.close(fd)
        convert(a.ifc.resolve(), dst, a.variant, a.limit, a.target_tag, max(1,a.workers))
    finally:
        lock.unlink(missing_ok=True)
