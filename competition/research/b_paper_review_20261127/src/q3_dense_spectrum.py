import sys
LEARNER=sys.argv[1] if len(sys.argv)>1 else 'hgb'
if LEARNER not in {'hgb','pls'}: raise ValueError('Choose hgb or pls')
from pathlib import Path
import numpy as np,pandas as pd,time,sys
from sklearn.model_selection import GroupKFold
from scipy.signal import lfilter
from threadpoolctl import threadpool_limits
root=Path('competition/research');sys.path.insert(0,str(root/'b_deep5h_20261126/src'))
from common import load_heats,fit_hgb
from transport_clock_study import optical_state
from sklearn.cross_decomposition import PLSRegression
hs=load_heats();Tf=[0,4,20,60];bank={v:[] for v in Tf};groups=[];targets=[];tt=[]
for h in hs:
 raw=optical_state(h);targets.append(h['gas']);tt.extend(h['time_s']);groups.extend([h['heat']]*len(raw));bank[0].append(raw)
 for T in Tf[1:]:
  a=-np.expm1(-.5/T);b=1-a
  def filt(x):
   return lfilter([a],[1,-b],x,axis=0,zi=b*x[0:1].astype(float))[0].astype(np.float32)
  ff=filt(raw);assert np.array_equal(ff[:41],filt(raw[:41]))
  bank[T].append(ff)
bank={k:np.concatenate(v) for k,v in bank.items()};g=np.array(groups);y=np.concatenate(targets);t=np.array(tt)
target=np.flatnonzero(t>=60.);gg=g[target];yy=y[target];allheat=np.unique(g);assert len(gg)==12389
folds=[]
for h in allheat:folds.append(('full',tuple(k for k in allheat if k!=h),(h,)))
for u,v in [('6B','6C'),('6C','6B')]: folds.append((u+'>'+v,tuple(k for k in allheat if k[:2]==u),tuple(k for k in allheat if k[:2]==v)))
def pred(x,a,b):
 if LEARNER=='hgb':return np.maximum(0,fit_hgb(x[a],yy[a],x[b]))
 m=PLSRegression(n_components=8,scale=True,max_iter=1000,tol=1e-6).fit(x[a],yy[a]); z=m.predict(x[b]);assert np.isfinite(z).all();return np.maximum(z,0.)
def errors(p,y,t):
 r=np.sqrt(np.mean((p-y)**2,axis=0));v=np.abs(np.trapezoid(p-y,t,axis=0))/np.trapezoid(y,t,axis=0);return np.r_[r,v]
start=time.perf_counter();results=[];ch=[]
with threadpool_limits(limits=2):
 for H in [0,10,20,30,40,50,60]:
  ix=target-2*H;assert np.array_equal(g[ix],gg) and np.max(abs(t[ix]+H-t[target]))==0.
  for label,S,V in folds:
   tr=np.flatnonzero(np.isin(gg,S));te=np.flatnonzero(np.isin(gg,V))
   inner=[(tr[a],tr[b]) for a,b in GroupKFold(3).split(tr,groups=gg[tr])]
   loss={};out={}
   for T in Tf:
    x=bank[T][ix];vals=[]
    for a,b in inner:
     p=pred(x,a,b);scale=np.maximum(yy[a].std(axis=0,ddof=1),.01)
     for h in np.unique(gg[b]):
      take=gg[b]==h;vals.append(np.mean(abs(p[take]-yy[b][take])/scale))
    loss[T]=np.mean(vals);out[T]=pred(x,tr,te)
   choose=min(Tf,key=lambda T:(loss[T],T));ch.append((label,','.join(V),H,choose))
   for name,p in list(out.items())+[('nested',out[choose])]:
    for h in V:
     use=gg[te]==h;results.append((label,h,H,str(name),*errors(p[use],yy[te][use],t[target][te][use])))
  res=pd.DataFrame(results,columns=['domain','heat','H','T','CO2','CO','vol2','vol1'])
  p=res[(res.H==H)&(res['T']=='nested')].groupby('domain')[['CO2','CO']].mean()
  print('LEAD',H,'nested',p.round(4).to_dict(),'elapsed_s',round(time.perf_counter()-start),flush=True)
res=pd.DataFrame(results,columns=['domain','heat','H','T','CO2','CO','vol2','vol1'])
print('Dense optical spectrum, 686 variables, no oxygen or time coordinate as a predictor; complete support at v>=60 s')
print('full per-lead nested results',res[(res.domain=='full')&(res['T']=='nested')].groupby('H')[['CO2','CO','vol2','vol1']].mean().round(4).to_string())
print('H0 by filter',res[res.H==0].groupby(['domain','T'])[['CO2','CO','vol2','vol1']].mean().round(4).to_string())
print('selected filter counts',pd.DataFrame(ch,columns=['domain','h','H','T']).groupby(['domain','T']).size().to_string())
