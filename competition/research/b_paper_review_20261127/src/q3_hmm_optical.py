from pathlib import Path
import numpy as np,pandas as pd,time,sys,json
from scipy.special import softmax
from scipy.spatial.distance import cdist
from sklearn.model_selection import GroupKFold
root=Path('competition/research');study=root/'b_integrated_20261126/results/full_v1'
with np.load(root/'b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz') as d:
 x=d['x93'].astype(float);g=d['g'];t=d['t'];c=d['C'];y=d['y']
hs=np.unique(g);H={};t0=time.perf_counter()
def prep(v):
 z=v[:,[85,86,87,89]];ref=np.array([np.median(z[:i+1],axis=0) for i in range(min(len(z),21))])
 if len(v)>21:ref=np.concatenate([ref,np.repeat(ref[-1:],len(z)-len(ref),axis=0)])
 return np.column_stack((z,z-ref,v[:,91]))
for h in hs:
 use=g==h;H[h]={'x':prep(x[use]),'t':t[use],'C':c[use],'y':y[use]}
 assert np.array_equal(H[h]['x'][:31],prep(x[use][:31]))
# Tuple mode, mismatch scale. Optical emission refers to a causal spectral observation; every filter uses native time increments.
modes=['clock','optical','C','Copt'];conf=[('clock',1.)]+[(m,s) for m in modes[1:] for s in (.6,1.2,2.4)]
def pair(src,tar,start=0,verify=False):
 S,T=H[src],H[tar];idx=np.flatnonzero(S['t']>=start)[::4];it=np.flatnonzero(T['t']>=start)
 xx=S['x'][idx];dims=np.array([0,1,2,4,5,6,7,8]);sd=np.maximum(np.quantile(xx[:,dims],.75,axis=0)-np.quantile(xx[:,dims],.25,axis=0),.06)
 zz=T['x'][it][:,dims]/sd;vv=xx[:,dims]/sd
 do=np.minimum(cdist(zz,vv,'cityblock')/len(dims),10.)
 dc=np.minimum(np.abs(T['C'][it,None]-S['C'][idx]) / 120.,10.)
 obs={'optical':do,'C':dc,'Copt':.5*(do+dc)}
 def run(n):
  K=len(conf);q=np.zeros((K,len(idx)));q[:,0]=1.;ev=np.zeros(K);pg=np.empty((K,n,2));le=np.empty((K,n));gas=S['y'][idx];prior=np.empty_like(q);L=np.ones_like(q)
  for i in range(n):
   if i:
    # A mean progression of 0.25 donor index per native target frame. The final donor state is absorbing.
    prior[:]=.77*q;prior[:,1:]+=.21*q[:,:-1];prior[:,2:]+=.02*q[:,:-2];prior[:,-1]+=.23*q[:,-1]+.02*q[:,-2]
   else:prior[:]=q
   for j,(m,sig) in enumerate(conf[1:],start=1):
    # Temper updates because the 0.5 s records have strong serial dependence.
    L[j]=np.exp(-.15*obs[m][i]/sig)
   a=prior*L;norm=a.sum(axis=1);q=a/norm[:,None];ev=.975*ev+.025*np.log(np.maximum(norm,1e-25));le[:,i]=ev
   pg[:,:,0][:,i]=q@gas[:,0];pg[:,:,1][:,i]=q@gas[:,1]
  return pg,le
 pg,le=run(len(it))
 if verify:
  sub,sl=run(43); assert np.array_equal(pg[:,:43],sub) and np.array_equal(le[:,:43],sl)
 return pg.astype(np.float32),le.astype(np.float32)
def allstudy(start,protocols):
 pool={}
 for si,s in enumerate(hs):
  for h in hs:
   if h!=s:pool[s,h]=pair(s,h,start,verify=si==0)
  if (si+1)%5==0:print('donors complete',start,si+1,'elapsed',round(time.perf_counter()-t0),flush=True)
 def mix(archive,h,j,r):
  p=np.stack([pool[s,h][0][j] for s in archive]);e=np.stack([pool[s,h][1][j] for s in archive])
  return p.mean(axis=0) if r=='equal' else np.sum(p*softmax(20.*e,axis=0)[:,:,None],axis=0)
 def evalp(h,p):
  b=H[h];m=b['t']>=start;target=b['y'][m];tm=b['t'][m];err=p-target
  return np.r_[np.sqrt(np.mean(err**2,axis=0)),abs(np.trapezoid(err,tm,axis=0))/np.trapezoid(target,tm,axis=0)]
 rows=[];choices=[]
 for tag,S,test in protocols:
  ix=np.flatnonzero(np.isin(g,S)&(t>=start));gg=g[ix];inn=[(list(np.unique(gg[a])),list(np.unique(gg[b]))) for a,b in GroupKFold(3).split(ix,groups=gg)]
  for mode in modes:
   sets=[(i,v) for i,(m,s) in enumerate(conf) if m==mode for v in (['equal'] if mode=='clock' else ['equal','recent'])]
   losses={q:[] for q in sets};b0=[]
   for A,V in inn:
    for h in V:
     b0.append(evalp(h,mix(A,h,0,'equal'))[:2])
     for q in sets:losses[q].append(evalp(h,mix(A,h,*q))[:2])
   den=np.mean(b0,axis=0);best=min(sets,key=lambda q:np.mean(np.mean(losses[q],axis=0)/den))
   choices.append((tag,mode,','.join(test),conf[best[0]],best[1]))
   for h in test:rows.append((tag,h,mode,*evalp(h,mix(S,h,*best))))
 return rows,choices
ids=list(hs);rows,choices=allstudy(0,[('full',[s for s in ids if s!=h],[h]) for h in ids])
d2,c2=allstudy(60,[(u+'>'+v,[s for s in ids if s[:2]==u],[s for s in ids if s[:2]==v]) for u,v in [('6B','6C'),('6C','6B')]])
f=pd.DataFrame(rows+d2,columns=['tag','held','mode','CO2','CO','vol2','vol1'])
print('forward-only spectral/oxygen alignment to archive; no target-gas/terminal length used in recursion');print(f.groupby(['tag','mode']).mean(numeric_only=True).round(4).to_string())
print('per heat optical and fused',f[(f.tag=='full')&f['mode'].isin(['optical','Copt'])].round(4).to_string(index=False))
print('choices',pd.DataFrame(choices+c2,columns=['tag','mode','h','choice','mix']).groupby(['tag','mode','choice','mix']).size().to_string())
