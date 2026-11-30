from pathlib import Path
import sys,numpy as np,pandas as pd
from scipy.interpolate import make_smoothing_spline
sys.path.insert(0,str(Path('competition/research/b_deep5h_20261126/src')))
from common import load_heats
hs=load_heats();events={'6C02057':376.,'6C02059':717.5};rows=[];counts=[]
for h in hs:
 t=h['time_s'];y=h['gas'];c=h['oxygen_m3'];dc=np.diff(c,prepend=c[0]);cand=np.zeros(len(t))
 for i in np.flatnonzero(dc>0):
  a=dc[max(0,i-40):i];a=a[a>0]
  if len(a)>=5:cand[i]=dc[i]/np.median(a)
 for k in (10,20,30,60):
  n=0;hits=0;centers=set()
  for st in range(4,len(t)-k-4):
   n+=1;right=st+k; peak=st+np.argmax(cand[st:right+1])
   if cand[peak]<3:continue
   before=y[st-3:st].mean(axis=0);after=y[right:right+3].mean(axis=0)
   if not np.all(after<.4*np.maximum(before,.05)) or not np.all(before-after>5):continue
   hits+=1;centers.add(float(t[peak]));z=np.arange(st,right);yx=y[z]
   linear=np.column_stack([np.interp(z,[st-1,right],[a,b]) for a,b in zip(y[st-1],y[right])])
   opts={'linear':linear}
   for shift in (0,-1,1,-2,2,-4,4):
    m=int(np.clip(peak+shift,st,right));nodes=[st-1,m-1,m,right]
    ux,ii=np.unique(nodes,return_index=True);vals=np.stack((y[st-1],np.median(y[st-3:st],axis=0),np.median(y[right:right+3],axis=0),y[right]))[ii]
    vals[0]=y[st-1];vals[-1]=y[right]
    pred=np.column_stack([np.interp(z,ux,col) for col in vals.T]);opts[str(shift)]=pred
   for model,p in opts.items():
    e=np.sqrt(np.mean((p-yx)**2,axis=0));rows.append((h['heat'],round(t[peak],2),st,k,model,*e))
  counts.append((h['heat'],k,n,hits,tuple(sorted(centers))))
f=pd.DataFrame(rows,columns=['heat','peak_s','st','k','mode','CO2','CO']);dd=pd.DataFrame(counts,columns=['heat','k','tried','hits','landmarks'])
print('all windows and triggers by length',dd.groupby('k')[['tried','hits']].sum().to_string());print('unique chosen landmarks, including any other time',dd[dd.hits>0].to_string(index=False))
print('error by marker shift in 0.5-second frames, average within event then across events',f.groupby(['heat','peak_s','k','mode'])[['CO2','CO']].mean().groupby(['k','mode']).mean().round(3).to_string())
