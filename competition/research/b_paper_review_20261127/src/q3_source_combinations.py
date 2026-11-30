N_VALUES=[9,8]
from pathlib import Path
import numpy as np,pandas as pd,json
from itertools import product
from scipy.ndimage import gaussian_filter1d
from scipy.special import softmax
root=Path('competition/research')
study=root/'b_integrated_20261126/results/full_v1'
with np.load(root/'b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz') as cache: d={k:cache[k] for k in ['g','y','C','t','x93']}
gases=['CO2','CO'];names=np.unique(d['g']);heats={}
for s in names:
 i=d['g']==s
 x=d['x93'][i,88:92].astype(float)
 heats[s]=dict(c=np.maximum.accumulate(d['C'][i]),b=x[:,1],drop=x[:,3],t=d['t'][i],y=d['y'][i])
grid=np.arange(0,np.ceil(max(max(v['c']) for v in heats.values())/5)*5+10,5.)
widths=(40,120);modes=('C','C_t','C_light','C_t_light');preds={}
for w in widths:
 for s,v in heats.items():
  # Source trajectories are the only quantities containing gas observations.
  bins=np.clip(np.rint(v['c']/5).astype(int),0,len(grid)-1)
  cnt=np.bincount(bins,minlength=len(grid)).astype(float)
  den=gaussian_filter1d(cnt,w/5,mode='constant',truncate=5)
  values=np.column_stack((v['y'],v['t'],v['b'],v['drop']))
  sumv=np.column_stack([np.bincount(bins,weights=col,minlength=len(grid)) for col in values.T])
  ker=gaussian_filter1d(sumv,w/5,axis=0,mode='constant',truncate=5)
  good=(den>1e-10)&(grid>=v['c'][0]-5)&(grid<=v['c'][-1]+5)
  curve=ker[good]/den[good,None]
  for h,target in heats.items():
   if s==h:continue
   c=target['c'];cur=np.column_stack([np.interp(c,grid[good],col) for col in curve.T])
   out=np.maximum(np.maximum(0,v['c'][0]-c),np.maximum(0,c-v['c'][-1]))
   tdist=((target['t']-cur[:,2])/80.)**2
   bdist=((target['b']-cur[:,3])/.8)**2+((target['drop']-cur[:,4])/.8)**2
   for mode in modes:
    extra=(tdist if '_t' in mode else 0)+(bdist if 'light' in mode else 0)
    preds[w,mode,s,h]=(cur[:,:2],-.5*((out/120.)**2+extra))
opts=list(product(widths,modes))
def predict(h,S,op):
 pairs=[preds[op[0],op[1],s,h] for s in S]
 v=np.stack([x for x,_ in pairs]);w=softmax(np.stack([z for _,z in pairs]),axis=0)
 return (v*w[:,:,None]).sum(axis=0)
def RM(h,p):return np.sqrt(np.mean((p-heats[h]['y'])**2,axis=0))
def measures(h,p):
 y,t=heats[h]['y'],heats[h]['t']; return RM(h,p),np.abs(np.trapezoid(p-y,t,axis=0))/np.trapezoid(y,t,axis=0)

from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
import sys,time,itertools
sys.path.insert(0,str(root/'b_integrated_20261126/src'));import integrated_q3 as mm
with np.load(root/'b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz') as cc:xd=mm.matrices({k:cc[k] for k in cc.files})
X={'C':xd['oxygen'],'Ct':np.column_stack([xd['oxygen'],d['t'].astype(np.float32)]),'CL':xd['C_brightness5'],'CLt':np.column_stack([xd['C_brightness5'],d['t'].astype(np.float32)])}
# The named replica allows time in the reference branch, while the global tree uses only C and lights.
modelmap={'C':'C','Ct':'Ct','CL':'CL','CLt':'CLt','replica':'CL'}
permitted={'C':('C',),'Ct':('C','C_t'),'CL':('C','C_light'),'CLt':modes,'replica':modes}
# Only per-fold predictions for groups outside the fitting set enter either selection or the outer scores.
predbank={};allcurves={};basemetrics={};optscore={};t0=time.perf_counter()
def er(h,y):
 return np.sqrt(np.mean((heats[h]['y']-y)**2,axis=0))
def vol(h,y):
 v=heats[h];return np.abs(np.trapezoid(y-v['y'],v['t'],axis=0))/np.trapezoid(v['y'],v['t'],axis=0)
def baselearn(S):
 S=tuple(sorted(S))
 if S not in predbank:
  tr=np.isin(d['g'],S);te=~tr;g=d['g'][tr];weight=np.ones(len(g))
  for h in S:weight[g==h]=len(g)/(len(S)*sum(g==h))
  bins={}
  for typ,x in X.items():
   pr=np.maximum(mm.legacy.fit_hgb(x[tr],d['y'][tr],x[te],weight=weight),0).astype(float)
   for h in names:
    if h not in S:bins[h,typ]=pr[d['g'][te]==h].copy()
  predbank[S]=bins
 return predbank[S]
def choose(S,sel,b):
 S=tuple(sorted(S));key=S,sel,b
 if key in optscore:return optscore[key]
 ix=np.flatnonzero(np.isin(d['g'],S));gg=d['g'][ix];scores={};den=[]
 allowed=[op for op in opts if op[1] in permitted[sel]]
 for a,v in GroupKFold(3).split(ix,groups=gg):
  tr=tuple(np.unique(gg[a]));va=np.unique(gg[v]);globalP=baselearn(tr)
  for h in va:
   den.append(er(h,globalP[h,b]))
   for op in allowed:
    p=predict(h,tr,op);scores.setdefault(op,[]).append(er(h,p))
 scale=np.mean(den,axis=0)
 q=min(allowed,key=lambda op:np.mean(np.mean(scores[op],axis=0)/scale));optscore[key]=q;return q
rows=[];cs=[]
with threadpool_limits(limits=2):
 for n in N_VALUES:
  for idx,S in enumerate(itertools.combinations(names,n)):
   A=baselearn(S)
   for family,b in modelmap.items():
    q=choose(S,family,b);cs.append((n,S,family,q))
    for h in names:
     if h in S:continue
     G=A[h,b];R=predict(h,S,q)
     for method,p in [('tree',G),('reference',R),('half',.5*(G+R))]:
      rows.append((n,S,h,family,method,*er(h,p),*vol(h,p)))
   if (idx+1)%25==0:print('source sets',n,idx+1,'elapsed',round(time.perf_counter()-t0),flush=True)
  print('completed source size',n,'elapsed',round(time.perf_counter()-t0),flush=True)
f=pd.DataFrame(rows,columns=['n','source','heat','family','method','CO2','CO','vol2','vol1']);g=f.groupby(['n','heat','family','method'])[['CO2','CO','vol2','vol1']].mean()
print('first average over source compositions within heat, then over ten heats; full support',g.groupby(['n','family','method']).mean().round(5).to_string())
pp=g.xs('half',level='method').unstack('family')
for n in N_VALUES:
 v=pp.loc[n]
 print('by heat RMSE improvement counts over matched process model',n,{(fm,gas):int((v[gas,fm]<v[gas,ref]).sum()) for fm,ref in [('CL','C'),('CLt','Ct'),('replica','Ct')] for gas in ['CO2','CO']})
if 9 in N_VALUES:
 print('worst/full 9',g.loc[9].xs('half',level='method').groupby('family').max().round(4).to_string());print('per-heat replica 9',g.loc[9].xs(('replica','half'),level=('family','method')).round(4).to_string())
