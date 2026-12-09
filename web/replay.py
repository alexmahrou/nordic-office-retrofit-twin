"""Hour-by-hour direct-solar replay, using the same physics as the seasonal catalog."""
import datetime as dt
import functools, json, sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'facade'))
from precompute import incident, score, solar

with (ROOT/'facade'/'era5-2024.json').open(encoding='utf-8-sig') as f:
    weather=json.load(f)
hour=weather['hourly']
samples=dict(zip(hour['time'],hour['direct_normal_irradiance']))
DATES=('2024-03-20','2024-06-21','2024-08-15')
@functools.lru_cache(maxsize=3)
def day(date):
    if date not in DATES:raise ValueError('Unsupported weather date')
    midnight=dt.datetime.fromisoformat(date)
    starts=[midnight+dt.timedelta(hours=i) for i in range(24)]
    end=[(t+dt.timedelta(hours=1)).isoformat(timespec='minutes') for t in starts]
    dni=np.array([samples[x] for x in end],dtype=float)
    if len(dni)!=24 or not np.isfinite(dni).all():raise ValueError('Incomplete weather day')
    sun=np.array([solar(t+dt.timedelta(minutes=30)) for t in starts])
    return dni,sun

def run(date,plan,windows):
    dni,sun=day(date)
    by_tag={}
    base=np.zeros(24)
    blocked=np.zeros(24)
    changes={r['tag']:r for r in plan['rows']}
    for w in windows.values():
        if not ((plan['scope']=='All' or w['aspect']==plan['scope']) and (plan['level']=='All' or w['level']==plan['level'])):continue
        dot=sun[:,:2]@np.array(w['n'])
        baseline=np.where((dot>0)&(sun[:,2]>0),dni*dot*w['w']*w['h']/1000,0)
        shade=np.zeros(24)
        row=changes.get(w['tag'])
        if row:
            opt=next(o for o in w['options'] if o['name']==row['name'] and o['depth']==row['depth'] and o['tilt']==row['tilt'])
            for i in np.nonzero(baseline)[0]:
                shade[i]=score(w,opt,incident(w,sun[i:i+1],dni[i:i+1]))
            assert np.all(shade>=0) and np.all(shade<=baseline+1e-7)
        by_tag[w['tag']]=[baseline.round(4).tolist(),shade.round(4).tolist()]
        base+=baseline
        blocked+=shade
    assert len(by_tag)==plan['eligible']
    return dict(date=date,timezone='UTC',dni=dni.tolist(),sun=sun.tolist(),baseline=base.round(3).tolist(),
                blocked=blocked.round(3).tolist(),windows=by_tag,lat=60.47472,lon=25.09493,
                source='ERA5 historical reanalysis via Open-Meteo')
