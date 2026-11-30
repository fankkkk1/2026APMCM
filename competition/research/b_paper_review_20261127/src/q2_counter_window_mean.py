from pathlib import Path
import sys,numpy as np,pandas as pd,time
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path('competition/research/b_deep5h_20261126/src')))
from common import load_heats
from refinement_counter import safe_fit
from q2_curvature import physical_flow
hs=load_heats();events={'6C02057':376.,'6C02059':717.5}
old=[('D2',s,l) for s in (5.,10.,20.) for l in (1e-5,.001,.1)]
phys=[('curvature',5.,v) for v in (1e-7,1e-6,1e-5,1e-4,.001,.01)]
def mask(n,c,k):
 left=int(np.clip(c-k//2,1,n-k-1));z=np.zeros(n,bool);z[left:left+k]=True;return z
def estimate(h,keep,par):
 t=h['time_s']; c=h['oxygen_m3'].copy(); c[~keep]=np.nan
 # Deliberate NaN mutation makes hidden counter values unavailable to both routines.
 v,s,l=par
 if v=='D2': a=safe_fit({**h,'oxygen_m3':c},keep,s,l)
 else:a=physical_flow(t,c,s,l,keep)
 if not np.all(np.isfinite(a['c'])) or a['iterations']>=30:raise RuntimeError('nonfinite or failed convergence')
 assert a['q'].min()>-1e-8
 return a['c']
rows=[];bad=[];start=time.perf_counter()
with threadpool_limits(limits=2):
 for h in hs:
  n=len(h['time_s']);t=h['time_s'];c=h['oxygen_m3']
  schedules=[('ordinary',int(round(v*(n-1)))) for v in [.10,.20,.30,.40,.50,.60,.70,.80,.90]]
  if h['heat'] in events:schedules.append(('jump',int(np.searchsorted(t,events[h['heat']]))))
  for k in (21,41,81):
   for typ,center in schedules:
    outer=mask(n,center,k);inn=[]
    for v in [.33,.67]:
     possible=[u for u in range(1+k//2,n-1-k//2) if not np.any((outer|np.logical_or.reduce(inn) if inn else outer)[u-k//2-1:u+k//2+2])]
     jj=min(possible,key=lambda u:abs(u-v*(n-1)))
     inn.append(mask(n,jj,k))
    pred={'linear':np.interp(t,t[~outer],c[~outer])}
    for name,options in [('D2',old),('curvature',phys)]:
     trials=[]
     for par in options:
      try:
       errs=[]
       for m in inn:
        p=estimate(h,~(outer|m),par);errs.append(np.sqrt(np.mean((p[m]-c[m])**2)))
       trials.append((np.mean(errs),par))
      except (RuntimeError,ValueError) as e:bad.append((h['heat'],k,center,name,str(e)))
     for _,par in sorted(trials,key=lambda u:(u[0],u[1][1],-u[1][2])):
      try:pred[name]=estimate(h,~outer,par);break
      except (RuntimeError,ValueError) as e:bad.append((h['heat'],k,center,name,str(e)))
    a=np.flatnonzero(outer)
    for model,p in pred.items():
     for W in [1,5,10,20]:
      st=a[:-2*W];en=a[2*W:]
      if not len(st):continue
      obs=(c[en]-c[st])/W;fit=(p[en]-p[st])/W
      rows.append((h['heat'],typ,center,k,W,model,len(st),np.sqrt(np.mean((obs-fit)**2)),np.mean(fit-obs),np.sqrt(np.mean((p[a]-c[a])**2))))
  print('averaged flow done',h['heat'],'elapsed',round(time.perf_counter()-start),flush=True)
f=pd.DataFrame(rows,columns=['heat','context','center','k','W','model','pairs','RMSE','bias','Crmse'])
p=f.groupby(['heat','context','k','W','model']).RMSE.mean().groupby(['context','k','W','model']).mean().unstack()
print('RMSE native finite increment over window W in m3/s; gaps k frames, heat-equal',p.round(4).to_string())
print('Cumulative m3 RMSE',f[f.W==1].groupby(['heat','context','k','model']).Crmse.mean().groupby(['context','k','model']).mean().unstack().round(4).to_string())
print('counts',f.groupby('model').size().to_dict(),'failed parameter fits',len(bad),'first five',bad[:5],flush=True)
