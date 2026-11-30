from pathlib import Path
import sys,numpy as np,pandas as pd
from itertools import product
root=Path('competition/research/b_deep5h_20261126')
sys.path.insert(0,str(root/'src'))
from common import load_heats
H={h['heat']:h for h in load_heats()};high='6C02057'
def cross(t,x,v):
 inds=np.flatnonzero(x>=v)
 return float(t[inds[0]]) if len(inds) else np.nan
def gas_event(h,j,v):
 return cross(h['time_s'],h['gas'][:,j],v)
rows=[]
for j,v in product([0,1],[.5,1.,2.,3.,5.]):
 events={h:gas_event(z,j,v) for h,z in H.items()}
 progress={h:z['oxygen_m3']-z['oxygen_m3'][0] for h,z in H.items()}
 K={h:np.interp(events[h],H[h]['time_s'],progress[h]) for h in H}
 for setting in ['ten','nine']:
  names=[h for h in H if setting=='ten' or h!=high]
  for name in names:
   Z=H[name];T=Z['time_s'];C=progress[name];q=np.polyfit(T[:21],C[:21],1)[0];tr=[h for h in names if h!=name];k=np.median([K[h] for h in tr]);ttrue=events[name]
   sref=np.median([events[h] for h in tr])
   x=np.array([1/np.polyfit(H[h]['time_s'][:21],progress[h][:21],1)[0] for h in tr]);ls=x@np.array([events[h] for h in tr])/(x@x)
   p0=ls/q;vol_alarm=cross(T,C,k)
   for family,p,issue in [('ten_second_fixed_rate',p0,10.),('ten_second_volume_forecast',10.+(k-C[20])/q,10.),('counter_alarm',vol_alarm,vol_alarm),('median_clock',sref,10.)]:
    rows.append((['CO2','CO'][j],v,setting,name,family,ttrue,p,issue,ttrue-issue))
f=pd.DataFrame(rows,columns=['gas','threshold','set','heat','method','truth','pred','issue','usable_lead'])
f['ae']=abs(f.pred-f.truth)
print('MAE seconds at unit threshold',f[f.threshold==1.0].groupby(['gas','set','method'])['ae'].mean().unstack().round(3).to_string())
print('Full CO2 rate/online-volume sensitivity',f[(f.gas=='CO2')&(f['set']=='ten')].groupby(['threshold','method']).ae.mean().unstack().round(3).to_string())
print('All test events observed and alarm after 10-s prediction origin', np.isfinite(f.pred).all(),f.issue.min())
print('on-line volume alarms, full ten, threshold 1; a negative signed lead means an alarm after the true event')
print(f[(f.method=='counter_alarm')&(f.threshold==1.)&(f['set']=='ten')].groupby('gas').usable_lead.agg(['min','median','max']).round(3))
