
"""Assemble the concrete Level 03 southwest facade screening catalog from USD and ERA5."""
from pathlib import Path
import datetime as dt, json, math
import numpy as np
D=Path(__file__).resolve().parent
LAT=60.47472; LON=25.09493
def solar(t):
    # NOAA fractional-year approximation, UTC input; unit vector east,north,up.
    h=t.hour+t.minute/60
    g=2*math.pi/365*(t.timetuple().tm_yday-1+(h-12)/24)
    eq=229.18*(.000075+.001868*math.cos(g)-.032077*math.sin(g)-.014615*math.cos(2*g)-.040849*math.sin(2*g))
    d=(.006918-.399912*math.cos(g)+.070257*math.sin(g)-.006758*math.cos(2*g)+.000907*math.sin(2*g)-.002697*math.cos(3*g)+.00148*math.sin(3*g))
    a=math.radians((h*60+eq+4*LON)/4-180); p=math.radians(LAT)
    return [-math.cos(d)*math.sin(a), math.cos(p)*math.sin(d)-math.sin(p)*math.cos(d)*math.cos(a),
            math.sin(p)*math.sin(d)+math.cos(p)*math.cos(d)*math.cos(a)]
def reads(y, summer):
    d=json.loads((D/f'era5-{y}.json').read_text(encoding='utf-8-sig'))
    assert d['hourly_units']['direct_normal_irradiance']=='W/m²'
    out=[]
    for t,v in zip(d['hourly']['time'],d['hourly']['direct_normal_irradiance']):
        x=dt.datetime.fromisoformat(t)-dt.timedelta(minutes=30)
        if x.year==y and x.month in ((6,7,8) if summer else (2,3)):
            assert v is not None
            out.append((x,max(0.,v)))
    assert len(out)>1400 and max(v for x,v in out)>300
    return np.array([solar(x) for x,v in out]),np.array([v for x,v in out])
def types():
    yield dict(name='None',mode='none',depth=0,tilt=0)
    for depth in (.25,.45,.65,.85):
        for tilt in (0,15,30):
            yield dict(name='Overhang',mode='top',depth=depth,tilt=tilt)
        for mode in ('left','right','both'):
            yield dict(name={'left':'Left fin','right':'Right fin','both':'Twin fins'}[mode],mode=mode,depth=depth,tilt=0)
def incident(w,s,d):
    n=s[:,:2]@np.array(w['n']); u=s[:,:2]@np.array(w['u']); z=s[:,2]
    wt=np.where((n>0)&(z>0),d*n*w['w']*w['h']/1000,0)
    keep=wt>0
    return n[keep,None], u[keep,None], z[keep,None],wt[keep]
def ray_weights(w,opt,inc,sample=12):
    mode=opt['mode']; depth=opt['depth']; width=w['w']; height=w['h']
    n,u,z,wt=inc
    if mode=='none' or not len(wt):return np.zeros(len(wt))
    fractions=(np.arange(sample)+.5)/sample
    x,y=np.meshgrid((fractions-.5)*width,fractions*height)
    x=x.ravel();y=y.ravel()
    if mode=='top':
        slope=math.tan(math.radians(opt['tilt']))
        t=(height+.10-y)/(z+slope*n)
        mask=(t*n<=depth)&(np.abs(x+t*u)<=width/2+.06)
    else:
        mask=np.zeros((len(wt),len(x)),dtype=bool)
        for sign in ((-1,1) if mode=='both' else (-1,) if mode=='left' else (1,)):
            with np.errstate(divide='ignore',invalid='ignore'):
                t=(sign*(width/2+.025)-x)/u
                zz=y+t*z
                mask|=(t>0)&(t*n<=depth)&(zz>=0)&(zz<=height+.10)
    return mask.mean(axis=1)
def score(w,opt,inc,sample=12):
    return float(inc[-1]@ray_weights(w,opt,inc,sample))
def area(w,o):
    d=o['depth']
    if o['mode']=='top':return (w['w']+.12)*d/math.cos(math.radians(o['tilt']))
    return (w['h']+.10)*d*(2 if o['mode']=='both' else 1)
if __name__=='__main__':
    geometry=json.loads((D/'exterior.json').read_text(encoding='utf-8-sig'))
    assert abs(geometry['north'][0])<1.e-7 and geometry['north'][1]>.9999
    windows=[x for x in geometry['windows'] if x['level']=='Level_03' and 210<x['az']<250]
    windows.sort(key=lambda x:x['orig'][0])
    assert len(windows)==9
    weather={k:reads(y,b) for y,b,k in [(2023,True,'summerFit'),(2023,False,'winterFit'),(2024,True,'summerCheck'),(2024,False,'winterCheck')]}
    totals={k:0. for k in weather}
    for w in windows:
        inc={k:incident(w,s,v) for k,(s,v) in weather.items()}
        w['base']={k:float(a[-1].sum()) for k,a in inc.items()}
        for k,v in w['base'].items(): totals[k]+=v
        w['options']=[dict(o,area=area(w,o),**{k:score(w,o,a) for k,a in inc.items()}) for o in types()]
    data=dict(windows=windows,total=totals,scenario='Nordic author site reference (not an occupied building)',lat=LAT,lon=LON)
    (D/'catalog.json').write_text(json.dumps(data,allow_nan=False),encoding='utf-8')
    from optimize import solve
    for b in (0,3,5,8,14):
        out=solve(data,b,20)
        print(b,len(out['rows']),out['metrics'])
    print('geometry',len(windows),'options/window',len(windows[0]['options']),'baseline',totals)
