from pathlib import Path
import sys,numpy as np,pandas as pd,time
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
root=Path('competition/research');sys.path.insert(0,str(root/'b_integrated_20261126/src'));import integrated_q3 as m
with np.load(root/'b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz') as c:d={k:c[k] for k in c.files}
xs=m.matrices(d);ng=d['g'];nt=d['t'];ny=d['y'];heat=np.unique(ng)
target=np.concatenate([np.flatnonzero((ng==h)&(nt>=60)) for h in heat]);g=ng[target];assert len(g)==12389
folds={}
for h in heat:
 tr=np.flatnonzero(g!=h); te=np.flatnonzero(g==h);folds[h]=(tr,te,[(tr[a],tr[b]) for a,b in GroupKFold(3).split(tr,groups=g[tr])])
sample_t=nt[target];rows=[];start=time.perf_counter();configs=['oxygen','contrasts6','C_brightness5','fusion_brightness6']
def fit(x,a,b,y):return np.maximum(0,m.fit(x[a],y[a],x[b],{}))
def rr(y,p):return np.sqrt(np.mean((y-p)**2,axis=0))
with threadpool_limits(limits=2):
 for H in range(0,61):
  origins=target-2*H;assert np.array_equal(ng[origins],g) and np.allclose(nt[origins]+H,sample_t)
  y=ny[target];x={key:xs[key][origins] for key in configs}
  for h in heat:
   tr,te,inn=folds[h]; losses={k:[] for k in ['oxygen','C_brightness5','fusion_brightness6']}
   for a,b in inn:
    for k in losses:
     pred=fit(x[k],a,b,y)
     losses[k].extend([rr(y[b][g[b]==v],pred[g[b]==v]) for v in np.unique(g[b])])
   l={k:np.mean(v,axis=0) for k,v in losses.items()};ch=min(configs[2:],key=lambda k:np.mean(l[k]/l['oxygen']))
   pr={k:fit(x[k],tr,te,y) for k in configs};pr['selected']=pr[ch]
   for k,p in pr.items():
    met=rr(y[te],p);v=np.abs(np.trapezoid(p-y[te],sample_t[te],axis=0))/np.trapezoid(y[te],sample_t[te],axis=0)
    rows.append((H,h,k,ch,*met,*v))
  if H%10==0:print('completed lead',H,'seconds, elapsed',round(time.perf_counter()-start),flush=True)
f=pd.DataFrame(rows,columns=['H','heat','model','choice','CO2','CO','vol2','vol1']);a=f.groupby(['H','model'])[['CO2','CO','vol2','vol1']].mean()
frozen=pd.read_csv(root/'b_deep5h_20261126/results/ablation_v1/macro_metrics.csv')
for H in [0,20,60]:
 for k in ['oxygen','contrasts6','fusion_brightness6']:
  for j,gas in enumerate(['CO2','CO']):
   e=frozen[(frozen.protocol=='common_H'+str(H))&(frozen.model==k)&(frozen.gas==gas)&(frozen.evaluation=='full')].rmse.item()
   assert abs(e-a.loc[(H,k),gas])<1e-7
print('anchor points for selected and spectrum-only',a[a.index.get_level_values('H').isin([0,5,10,15,20,25,30,40,50,60])&a.index.get_level_values('model').isin(['selected','contrasts6','oxygen'])].round(4).to_string(),flush=True)
for k in configs+['selected']:
 b=a.xs(k,level='model')
 for col in ['CO2','CO']:
  near=b.index[b[col]<=b[col].min()*1.02].to_numpy()
  print('profile',k,col,'min H/value',b[col].idxmin(),round(b[col].min(),4),'within 2pct H',near.tolist())
print('Cross-check against all 18 previously frozen values passed. profiles are descriptive, no physical lag inference.')
