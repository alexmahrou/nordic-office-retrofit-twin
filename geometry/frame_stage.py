
"""Author a review camera from real model bounds, without altering element identity."""
import sys, math
from pathlib import Path
from pxr import Usd, UsdGeom, Gf
for path in sys.argv[1:]:
    s=Usd.Stage.Open(path)
    if not s: raise RuntimeError(path)
    p=s.GetPrimAtPath('/NordicOffice/IfcWall')
    if not p or not p.IsValid(): p=s.GetDefaultPrim()
    b=UsdGeom.BBoxCache(Usd.TimeCode.Default(),[UsdGeom.Tokens.default_]).ComputeWorldBound(p).ComputeAlignedRange()
    center=b.GetMidpoint(); size=b.GetSize(); radius=max(size)*.56
    direction=Gf.Vec3d(1,-1,.70).GetNormalized()
    eye=center+radius*3.15*direction
    t=Gf.Matrix4d().SetLookAt(eye,center,Gf.Vec3d(0,0,1)).GetInverse()
    camera=UsdGeom.Camera.Define(s,'/DemoCamera')
    ops=camera.GetOrderedXformOps()
    (ops[0] if ops else camera.AddTransformOp()).Set(t)
    camera.CreateFocalLengthAttr(27)
    camera.CreateClippingRangeAttr(Gf.Vec2f(0.1,max(radius*25,300.0)))
    s.GetRootLayer().Save()
    Path(path).with_suffix('.framed').write_text(str(b),encoding='utf-8')
    print(path,str(b))
