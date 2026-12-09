
"""Deterministic optimization over per-window shade options. No external numerics needed."""
import math
def solve(catalog, budget, winter_pct):
    # Integer bins rounded UP in both dimensions. Conservative feasibility, not exact continuous optimum.
    b=int(budget*10+1e-8)
    w=int(winter_pct/100*catalog['total']['winterFit']*2+1e-8)
    states={(0,0):(0.,())}
    for win in catalog['windows']:
        nxt={}
        for key,(kwh,choices) in states.items():
            for i,opt in enumerate(win['options']):
                k=(key[0]+math.ceil(opt['area']*10-1e-9), key[1]+math.ceil(opt['winterFit']*2-1e-9))
                if k[0]>b or k[1]>w: continue
                v=kwh+opt['summerFit']
                if k not in nxt or v>nxt[k][0]+1e-9:
                    nxt[k]=(v,choices+(i,))
        states=nxt
    _,choices=max(states.items(), key=lambda x:(x[1][0],-x[0][0],-x[0][1]))[1]
    result=[dict(win=win, opt=win['options'][i]) for win,i in zip(catalog['windows'],choices) if i]
    return dict(rows=result, metrics={k:sum(x['opt'][k] for x in result) for k in ('area','summerFit','winterFit','summerCheck','winterCheck')})
