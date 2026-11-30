from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from threadpoolctl import threadpool_limits
from numpy.linalg import norm
import sys
base=Path('competition/research/b_deep5h_20261126')
sys.path.insert(0,str(base/'src'))
from common import load_heats
hs=load_heats()
sizes=(3,9,25)
centers=(450,589,767,770,900)
def inputs(raw,w,c,k):
 j=int(np.argmin(abs(w-c))); lo=j-k//2; hi=j+k//2
 y=raw[:,lo:hi+1].astype(float)
 left=raw[:,lo-1].astype(float);right=raw[:,hi+1].astype(float)
 frac=(w[lo:hi+1]-w[lo-1])/(w[hi+1]-w[lo-1])
 bridge=left[:,None]*(1-frac)+right[:,None]*frac
 features=np.column_stack([left, right]+[raw[:,a:b].mean(axis=1) for a,b in [(lo-6,lo-1),(hi+2,hi+7),(lo-16,lo-6),(hi+7,hi+17),(lo-31,lo-16),(hi+17,hi+32)]])
 X=np.log1p(features)
 # Four-channel context is sufficient for PCHIP on the bracketing interval.
 q=np.array([lo-2,lo-1,hi+1,hi+2]);pc=PchipInterpolator(w[q],raw[:,q],axis=1)(w[lo:hi+1])
 return X,bridge,y,pc
def summarize(f,method='ridge',weighted=False):
 p=f.groupby(['heat','width','method'])['loss'].mean().unstack('method')
 print(p.groupby('width').mean().round(5).to_string());print('heats lower than linear by width:',(p[method]<p['linear']).groupby('width').sum().to_dict())
 print('by center and width');print(f.groupby(['heat','center','width','method']).loss.mean().groupby(['center','width','method']).mean().unstack('method').round(5).to_string())

def prof(h,r):
 l,u=r; w=h['wavelength_nm'];I=h['intensity'];ind=(w>=l-3)&(w<=u+3)
 band=I[:,ind];v=np.mean(band,axis=1);good=(band.max(axis=1)<65535)&(v>=np.quantile(v,.50))
 log=np.log1p(band[good]);tmpl=np.median(log-log.mean(axis=1)[:,None],axis=0)
 return w[ind],tmpl
R=[(585.,593.),(763.,773.)]
P={h['heat']:[prof(h,r) for r in R] for h in hs}
def finddelta(s,t,anchor):
 steps=np.linspace(-2,2,81);cc=[]
 for shift in steps:
  v=[]
  for j in anchor:
   l,u=R[j];wx,tx=P[t][j];wz,tz=P[s][j];ix=(wx>=l)&(wx<=u);a=tx[ix];b=np.interp(wx[ix]+shift,wz,tz)
   v.append(np.corrcoef(a,b)[0,1])
  cc.append(np.mean(v))
 return steps[np.nanargmax(cc)]
D={};results=[]; pair_shifts=[]
for target in hs:
 t=target['heat'];wt=target['wavelength_nm']
 for c in (450,589,767,770,900):
  anchor=(1,) if c==589 else (0,) if c in (767,770) else (0,1)
  src=[h for h in hs if h['heat'][:2]!=t[:2]];tdata={k:inputs(target['intensity'],wt,c,k) for k in sizes}
  all_data={}
  for s in src:
   name=s['heat'];ws=s['wavelength_nm'];si=s['intensity']
   delta=D.setdefault((name,t,anchor),finddelta(name,t,anchor));pair_shifts.append((name,t,c,delta))
   for mode,shift in [('nominal',0),('registered',delta),('opposite',-delta)]:
    # resample only the needed target context without allocating the entire regridded spectrum
    j=np.argmin(abs(wt-c));ilon=j-50;ih=j+51;ww=wt[ilon:ih];q=ww+shift
    idx=np.searchsorted(ws,q,side='right')-1;assert idx.min()>=0 and idx.max()+1<len(ws)
    f=(q-ws[idx])/(ws[idx+1]-ws[idx]);raw=(1-f)*si[:,idx]+f*si[:,idx+1]
    for k in sizes:all_data[mode,name,k]=inputs(raw,ww,c,k)
  for k in sizes:
   Xtest,brid,y,pc=tdata[k]
   for mode in ['nominal','registered','opposite']:
    d=[all_data[mode,s['heat'],k] for s in src];X=np.concatenate([dd[0] for dd in d]);E=np.concatenate([np.log1p(dd[2])-np.log1p(dd[1]) for dd in d])
    weights=np.concatenate([np.repeat(1/(len(d)*len(dd[0])),len(dd[0])) for dd in d]);mu=weights@X;sd=np.maximum(np.sqrt(weights@(X-mu)**2),1e-6);A=(X-mu)/sd;inter=weights@E
    coef=np.linalg.solve(A.T@(weights[:,None]*A)+.01*np.eye(A.shape[1]),A.T@(weights[:,None]*(E-inter)))
    value=np.clip(np.expm1(np.log1p(brid)+inter+(Xtest-mu)/sd@coef),0,65535)
    results.append([t,c,k,mode,np.linalg.norm(value-y)/np.linalg.norm(y)])
res=pd.DataFrame(results,columns=['held','center','width','mode','rel'])
print('All recorded times, only opposite-group donor heats in training.')
print(res.groupby(['center','width','mode']).rel.mean().unstack().round(5).to_string())
print('number heat by center by width lower than nominal, 150 pairs',int((res.pivot_table(index=['held','center','width'],columns='mode',values='rel').registered<res.pivot_table(index=['held','center','width'],columns='mode',values='rel').nominal).sum()))
ps=pd.DataFrame(pair_shifts,columns=['s','t','c','delta']).assign(src=lambda x:x.s.str[:2])
print('shift nm applied at source interpolation, by source prefix and hidden center:',ps.groupby(['src','c']).delta.agg(['min','median','max']).round(3).to_string())
