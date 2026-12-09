"""Optional independent SciPy/HiGHS audit of the interactive whole-building optimizer."""
from pathlib import Path
import json, time
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csc_matrix
from optimize_building import solve
D=Path(__file__).resolve().parent
data=json.loads((D/'building-catalog.json').read_text(encoding='utf-8'))
ws=data['windows']
spec=[(i,o) for i,w in enumerate(ws) for o in w['options'][1:]]
n=len(spec)
rows=[];cols=[];vals=[]
for j,(i,o) in enumerate(spec):
    for r,v in ((i,1),(len(ws),o['area']),(len(ws)+1,o['winterFit'])):
        if v:rows.append(r);cols.append(j);vals.append(v)
A=csc_matrix((vals,(rows,cols)),shape=(len(ws)+2,n))
c=-np.array([o['summerFit'] for _,o in spec])
out={}
cases=((0,20),(80,0),(25,20),(80,20))
for b,w in cases:
    t=time.monotonic()
    r=solve(data,b,w,certify=True)
    v=r['metrics']['summerFit']
    assert b!=0 or v==0
    assert w!=0 or r['metrics']['winterFit']==0
    item=dict(result=v,upper=r['upper'],solve_s=round(time.monotonic()-t,2))
    if (b,w) in ((25,20),(80,20)):
        lim=np.array([1]*len(ws)+[b,w/100*data['total']['winterFit']])
        independent=milp(c,integrality=np.ones(n),constraints=LinearConstraint(A,-np.inf,lim),bounds=Bounds(0,1),
                         options={'time_limit':12,'mip_rel_gap':.001})
        assert independent.x is not None
        item.update(independent_feasible=-independent.fun, independent_upper=-independent.mip_dual_bound)
        assert independent.mip_dual_bound <= -v+1e-6 and v<=r['upper']+1e-8
    out[f'{b} m2 / {w}%']=item
    print(b,w,item,flush=True)
(D/'optimizer-audit.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
