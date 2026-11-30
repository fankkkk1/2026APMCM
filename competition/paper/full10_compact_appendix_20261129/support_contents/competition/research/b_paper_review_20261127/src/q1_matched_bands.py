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
rows=[]; ledger=[]
for c in centers:
 for k in sizes:
  d={h['heat']:inputs(h['intensity'],h['wavelength_nm'],c,k) for h in hs}
  for h in hs:
   name=h['heat']; batch=name[:2]; source=[u for u in d if u[:2]==batch and u!=name];assert len(source) in (3,5)
   X=np.concatenate([d[u][0] for u in source]); E=np.concatenate([np.log1p(d[u][2])-np.log1p(d[u][1]) for u in source])
   wt=np.concatenate([np.repeat(1/(len(source)*len(d[u][0])),len(d[u][0])) for u in source]);center=wt@X;scale=np.sqrt(wt@(X-center)**2);A=(X-center)/np.maximum(scale,1e-6);inter=wt@E
   coef=np.linalg.solve(A.T@(wt[:,None]*A)+.01*np.eye(A.shape[1]),A.T@(wt[:,None]*(E-inter)))
   xt,lin,y,pc=d[name]; proj=(xt-center)/np.maximum(scale,1e-6)@coef
   preds={'linear':lin,'PCHIP':pc,'template':np.clip(np.expm1(np.log1p(lin)+inter),0,65535),'ridge':np.clip(np.expm1(np.log1p(lin)+inter+proj),0,65535)}
   for i,f in enumerate([.1,.35,.6,.85]):
    middle=int(round((len(xt)-1)*f));lo=max(0,min(middle-68,len(xt)-137));sl=slice(lo,lo+137);yy=y[sl]
    for m,p in preds.items():
     e=p[sl]-yy; rows.append((name,c,k,i,m,norm(e)/norm(yy),np.sqrt(np.mean(e**2))))
    ledger.append((name,c,k,i))
f=pd.DataFrame(rows,columns=['heat','center','width','window','method','loss','rmse'])
old=pd.read_csv(base/'results/lowrank_blocks_v1/block_metrics.csv');old=old[(old.scoring=='all')&(old.axis=='wavelength')&old.method.isin(['linear','PCHIP'])]
keys=['heat','center','width','window','method']
check=f[f.method.isin(['linear','PCHIP'])].merge(old.rename(columns={'size':'width','location':'center'}),on=keys,validate='one_to_one');assert len(check)==1200
print('matched baseline count and maximum absolute error in relative L2',len(check),np.max(abs(check.relative_l2-check.loss)));assert np.allclose(check.relative_l2,check.loss,rtol=1e-6,atol=1e-8)
summarize(f)
print('absolute RMSE',f.groupby(['heat','width','method']).rmse.mean().groupby(['width','method']).mean().unstack().round(1).to_string())
