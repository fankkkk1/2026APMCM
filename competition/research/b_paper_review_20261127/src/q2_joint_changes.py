from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import make_smoothing_spline
import sys
sys.path.insert(0, str(Path('competition/research/b_deep5h_20261126/src')))
from common import load_heats
from gas_quality import clean_gas
hs=load_heats()
events={'6C02057':376.,'6C02059':717.5}
def missing_fit(t,y,c,start,length):
 z=np.arange(start,start+length); seen=np.ones(len(t),bool);seen[z]=False
 assert np.all(np.isfinite(y[seen]))
 yp=np.column_stack([clean_gas(t[seen],y[seen,i])[0] for i in (0,1)])
 cg=np.column_stack([np.maximum(0,make_smoothing_spline(t[seen],yp[:,j])(t[z])) for j in (0,1)])
 linear=np.column_stack([np.interp(t[z],t[seen],yp[:,j]) for j in (0,1)])
 jumps=np.diff(c,prepend=c[0]); votes=[]
 for i in range(start,start+length+1):
  prev=jumps[max(1,i-40):i];prev=prev[prev>0]
  if len(prev)>=5 and jumps[i]>=3*np.median(prev):votes.append((jumps[i]/np.median(prev),i))
 cut=max(votes)[1] if votes else None
 cond=(np.all(yp[start:start+3].mean(axis=0)<.4*np.maximum(yp[start-3:start].mean(axis=0),.05)) and np.all(yp[start-3:start].mean(axis=0)-yp[start:start+3].mean(axis=0)>5))
 if cut is None or not cond:return cg,linear,cg,None
 # Connect retained endpoints to robust pre/post levels and cross the detected step in one native interval.
 left=max(start-1,cut-1);right=min(cut,start+length)
 xs=np.array([start-1,left,right,start+length]); levels=np.stack((yp[start-1],np.median(yp[start-3:start],axis=0),np.median(yp[start:start+3],axis=0),yp[start]))
 xx,ind=np.unique(xs,return_index=True); yy=levels[ind].copy()
 yy[0]=yp[start-1];yy[-1]=yp[start]
 pp=np.array([np.interp(z,xx,yy[:,j]) for j in [0,1]]).T
 return cg,linear,pp,cut
rows=[]
for h in hs:
 t,c,gas=h['time_s'],h['oxygen_m3'],h['gas']
 cases=[('regular',0,20,round((len(t)-1)*f)-10) for f in [.2,.4,.6,.8]]
 if h['heat'] in events:
  mid=np.flatnonzero(t==events[h['heat']])[0]
  cases.extend([('tail',off,k,mid-k//2+off) for k in [10,20,30] for off in [-2,0,2] if mid+k//2+off+3<=len(t)])
 for typ,off,k,start in cases:
  y=gas.copy();y[start:start+k]=np.nan
  cg,li,gate,cut=missing_fit(t,y,c,start,k)
  truth=gas[start:start+k]
  for name,p in [('GCV',cg),('linear',li),('oxygen_jump',gate)]:
   e=np.sqrt(np.mean((p-truth)**2,axis=0))
   rows.append([h['heat'],typ,k,off,start,name,cut is not None,e[0],e[1]])
f=pd.DataFrame(rows,columns=['heat','support','length','offset','start','method','gated','CO2','CO'])
print('ordinary RMSE:',f[f.support=='regular'].groupby('method')[['CO2','CO']].mean().round(5))
print('event centred width20:',f[(f.support=='tail')&(f.length==20)&(f.offset==0)].to_string(index=False))
print('gate triggered regular',f.loc[(f.support=='regular')&(f.method=='oxygen_jump'),'gated'].sum(),'of 40')
print('event average per width across three placements then two heats:',f[f.support=='tail'].groupby(['heat','length','method'])[['CO2','CO']].mean().groupby(['length','method']).mean().round(3));print('event before/after every masked signal is NaN')
