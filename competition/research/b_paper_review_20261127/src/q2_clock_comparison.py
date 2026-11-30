import sys
ADD_OXYGEN='--oxygen' in sys.argv[1:]
from pathlib import Path
import sys,numpy as np,pandas as pd,time
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path('competition/research/b_deep5h_20261126/src')))
from common import load_heats,fit_hgb
from transport_clock_study import assemble
fixed=[(s,0) for s in (0,20,40,60,80,100,120)]
volume=[(0,0),(0,100),(0,250),(10,150),(20,250),(30,250),(0,400)]
opts=list(dict.fromkeys(fixed+volume))
hs=load_heats()
safe=[{**h,'oxygen_m3':np.maximum.accumulate(h['oxygen_m3'])} for h in hs]
X,y,g,t,orig,support=assemble(safe,opts); hh=np.unique(g)
cs=np.concatenate([h['oxygen_m3'][np.searchsorted(h['time_s'],t[g==h['heat']])]/1000 for h in safe]).astype(np.float32)
assert all(np.all(np.array(orig[p])<=t+1e-10) for p in opts)
if ADD_OXYGEN:X={p:np.column_stack([v,cs]) for p,v in X.items()}
print('design: rows',len(g),'features',next(iter(X.values())).shape[1], 'support per heat',[(k['heat'],k['n_receipts']) for k in support],flush=True)
def metric(m,p):return np.sqrt(np.mean((y[m]-np.maximum(p,0.))**2,axis=0))
def score(vvalid,yp,scale):
 return [np.mean(np.abs(np.maximum(yp[g[vvalid]==h],0.)-y[vvalid][g[vvalid]==h])/scale) for h in np.unique(g[vvalid])]
results=[];start=time.perf_counter()
with threadpool_limits(limits=2):
 for h in hh:
  tr=np.flatnonzero(g!=h);te=np.flatnonzero(g==h)
  folds=[(tr[a],tr[b]) for a,b in GroupKFold(3).split(tr,groups=g[tr])]
  profile={}
  for p in opts:
   scores=[]
   for a,b in folds:
    sc=np.maximum(np.std(y[a],axis=0,ddof=1),.01)
    yp=fit_hgb(X[p][a],y[a],X[p][b]);scores.extend(score(b,yp,sc))
   profile[p]=np.mean(scores)
  chosen={n:min(pool,key=lambda p:(profile[p],p)) for n,pool in [('fixed_time',fixed),('oxygen_time',volume)]}
  choose=dict(zero=(0,0),**chosen)
  pp={p:fit_hgb(X[p][tr],y[tr],X[p][te]) for p in set(choose.values())}
  oxygen_only=fit_hgb(cs[tr,None],y[tr],cs[te,None])
  m=metric(te,oxygen_only);results.append((h,'oxygen_only',0,0,*m))
  for n,p in choose.items():
   m=metric(te,pp[p]);results.append((h,n,*p,*m))
  print('OUTER',h,'choices',chosen,'conditional macro so far',pd.DataFrame(results,columns=['heat','method','s','k','CO2','CO']).groupby('method')[['CO2','CO']].mean().round(4).to_dict(),'elapsed_s',round(time.perf_counter()-start),flush=True)
print('FULL',pd.DataFrame(results,columns=['heat','method','s','k','CO2','CO']).to_string(index=False),flush=True)
