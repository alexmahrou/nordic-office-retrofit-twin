"""Interactive feasible multichoice optimizer with an independently checkable dual bound."""
def solve(catalog, budget, winter_pct, certify=False):
    ws = catalog['windows']
    B = max(0., budget)
    W = max(0., winter_pct/100*catalog['total']['winterFit'])
    opts = [[(o['area'],o['winterFit'],o['summerFit']) for o in w['options']] for w in ws]
    # Any nonnegative penalties give a valid Lagrangian upper bound.
    def bound(a,b):
        return a*B+b*W+sum(max(s-a*k-b*l for k,l,s in row) for row in opts)
    def ternary(f,high):
        lo = 0.
        for _ in range(18):
            x,y = (2*lo+high)/3,(lo+2*high)/3
            if f(x)<=f(y): high=y
            else: lo=x
        return (lo+high)/2
    hi_a = max((s/k for row in opts for k,l,s in row if k),default=0.)
    hi_b = max((s/l for row in opts for k,l,s in row if l>1e-7),default=0.)
    best = 0.
    positions = [0]*len(ws)
    upper = bound(0,0)
    if B>0:
        # Try a family of material/winter penalties; a second pass considers swaps.
        penalties = [(1/max(B,1e-9),f/max(W,1e-9)) for f in (.05,.2,.5,1.,2.,5.,15.)]
        for a,b in penalties:
            chosen = [0]*len(ws)
            area=loss=value=0.
            candidates=[]
            for i,row in enumerate(opts):
                for j,(k,l,s) in enumerate(row[1:],1):
                    if k<=B and l<=W and s>0:
                        candidates.append((s/max(1e-12,a*k+b*l),s,i,j))
            for _,_,i,j in sorted(candidates,reverse=True):
                k,l,s=opts[i][j]
                ok,ol,os=opts[i][chosen[i]]
                if s>os and area+k-ok<=B+1e-10 and loss+l-ol<=W+1e-10:
                    chosen[i]=j
                    area+=k-ok;loss+=l-ol;value+=s-os
            # Free unused budget by seeking higher value single replacements as a local polish.
            for _ in range(3):
                improved=False
                for i,row in enumerate(opts):
                    ok,ol,os=row[chosen[i]]
                    options=[(s,j) for j,(k,l,s) in enumerate(row) if s>os and area+k-ok<=B and loss+l-ol<=W]
                    if options:
                        _,j=max(options)
                        k,l,s=row[j]
                        chosen[i]=j
                        area+=k-ok;loss+=l-ol;value+=s-os
                        improved=True
                if not improved:break
            if value>best:
                best=value;positions=chosen
        # For fixed winter multiplier, choose the exact material breakpoint by
        # bisection; then minimize the resulting convex one-variable function.
        def with_b(b):
            lo=0.; hi=hi_a
            for _ in range(18):
                a=(lo+hi)/2
                used=0.
                for row in opts:
                    k,l,s=max(row,key=lambda e: e[2]-a*e[0]-b*e[1])
                    used+=k
                if used>B:lo=a
                else:hi=a
            return bound((lo+hi)/2,b)
        b=(ternary(with_b,hi_b) if W>0 else hi_b) if certify else 0.
        if certify: upper=min(upper,with_b(b),with_b(0))
    else: upper=0.
    rows=[dict(win=w,opt=w['options'][j]) for w,j in zip(ws,positions) if j]
    m={k:sum(x['opt'][k] for x in rows) for k in ('area','summerFit','winterFit','summerCheck','winterCheck')}
    assert m['area'] <= B+1e-8 and m['winterFit'] <= W+1e-8
    return dict(rows=rows,metrics=m,upper=max(upper,m['summerFit']))
