from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import nnls
import sys
base=Path('competition/research/b_deep5h_20261126')
sys.path.insert(0,str(base/'src'))
from common import load_heats
hs=load_heats()
cutoffs=[.5,1,2,3,5]
names=['mean_time','median_time','inv_ls','inv_median','intercept_inv','blend_nested']
def estimate(q,t,x,method):
 if method=='mean_time': return np.mean(t)
 if method=='median_time':return np.median(t)
 if method=='inv_ls':return np.dot(1/q,t)/np.dot(1/q,1/q)/x
 if method=='inv_median':return np.median(q*t)/x
 if method=='intercept_inv':
  b=nnls(np.column_stack((np.ones(len(q)),1/q)),t)[0];return b[0]+b[1]/x
 if method=='blend_nested':
  w=np.array([0.,.25,.5,.75,1.]);errs=[]
  for j in range(len(q)):
   keep=np.arange(len(q))!=j
   a=estimate(q[keep],t[keep],q[j],'median_time')
   b=estimate(q[keep],t[keep],q[j],'inv_median')
   errs.append(abs((1-w)*a+w*b-t[j]))
  j=np.argmin(np.mean(errs,axis=0))
  a=estimate(q,t,x,'median_time');b=estimate(q,t,x,'inv_median')
  return (1-w[j])*a+w[j]*b
def get(g,thr,consecutive):
 vv=[]
 for h in hs:
  t=h['time_s'];y=h['gas'][:,g];c=h['oxygen_m3'];sel=t<=10
  q=np.polyfit(t[sel],c[sel],1)[0]
  hits=np.flatnonzero(np.convolve((y>=thr).astype(int),np.ones(consecutive,dtype=int),mode='valid')==consecutive)
  if len(hits)==0: raise ValueError((h['heat'],thr))
  i=hits[0]; assert 0<i<len(t)
  vv.append((h['heat'],q,t[i],t[i-1],y[i],c[i]-c[0]))
 return pd.DataFrame(vv,columns=['h','q','t','left','read','C'])
rows=[]
for gas in [0,1]:
 for th in cutoffs:
  for n in [1,3,7]:
   e=get(gas,th,n)
   for sample in ['all','ordinary']:
    dd=e if sample=='all' else e[e.h!='6C02057']
    for held in dd.h:
     tr=dd[dd.h!=held];te=dd[dd.h==held].iloc[0]
     for m in names:
      pred=estimate(tr.q.to_numpy(),tr.t.to_numpy(),te.q,m)
      rows.append(dict(gas=['CO2','CO'][gas],threshold=th,consecutive=n,domain=sample,heat=held,method=m,pred=pred,truth=te.t,error=abs(pred-te.t),bias=pred-te.t))
f=pd.DataFrame(rows);p=f[f.consecutive==1].groupby(['gas','domain','threshold','method']).error.mean().unstack()
print('Error(s), LOHO fit anew for each domain');print(p.round(3).to_string())
print('Persistent threshold event sensitivity across 10, thresholds');print(f.groupby(['heat','gas','threshold','consecutive']).truth.first().unstack().sub(f.groupby(['heat','gas','threshold','consecutive']).truth.first().unstack()[1],axis=0).describe().round(3))
print('CO2 vs CO paired event times, threshold 1')
d1=get(0,1,1).set_index('h');d2=get(1,1,1).set_index('h')
print(pd.DataFrame({'q10':d1.q,'t_CO2':d1.t,'t_CO':d2.t,'CO_minus_CO2':d2.t-d1.t}).round(3).to_string())
print('CrossCheck')
z=p.loc[('CO2','all',1.)];assert abs(z.inv_ls-3.214)<.001 and abs(z.mean_time-7.067)<.001
z=p.loc[('CO2','ordinary',1.)];assert abs(z.inv_ls-3.384)<.002 and abs(z.mean_time-1.806)<.002
