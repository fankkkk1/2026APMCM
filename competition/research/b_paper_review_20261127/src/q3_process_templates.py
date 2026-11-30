from pathlib import Path
import json,itertools,time,sys
import numpy as np,pandas as pd
from scipy.ndimage import gaussian_filter1d
from scipy.special import softmax
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
R=Path('competition/research');sys.path.insert(0,str(R/'b_integrated_20261126/src'))
import integrated_q3 as impl
with np.load(R/'b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz') as f:d={k:f[k] for k in f.files}
H=sorted(set(d['g']));m=impl.matrices(d);heat={h:np.flatnonzero(d['g']==h) for h in H}
qearly={h:np.polyfit(d['t'][ix[:21]],d['C'][ix[:21]],1)[0] for h,ix in heat.items()}
cutoffs={'6C02057':376.,'6C02059':717.5}
def study(lead,start):
 source={};target={};source_curve={};opts=[(w,opt) for w in [40,120] for opt in ['C','CL']]
 for h,ix in heat.items():
  I=ix[d['t'][ix]>=max(start,lead)]; O=I-int(2*lead)
  assert np.array_equal(d['g'][I],d['g'][O]) and np.max(abs(d['t'][I]-d['t'][O]-lead))<1e-10
  target[h]=dict(y=d['y'][I],t=d['t'][I],group=d['g'][I],time_origin=d['t'][O],C=np.maximum.accumulate(d['C'][ix])[O-ix[0]],
                 b=d['x93'][O,89].astype(float),drop=d['x93'][O,91].astype(float),tree=m['C_brightness5'][O],oxy=m['oxygen'][O])
 spacing=5.;end=5*np.ceil(max(v['C'].max() for v in target.values())/5)+10;grid=np.arange(0,end,5.)
 for s in H:
  v=target[s];bin_=np.rint(v['C']/spacing).astype(int);ct=np.bincount(bin_,minlength=len(grid)).astype(float)
  arr=np.column_stack((v['y'],v['b'],v['drop']));tot=np.column_stack([np.bincount(bin_,weights=col,minlength=len(grid)) for col in arr.T])
  for w in [40,120]:
   den=gaussian_filter1d(ct,w/spacing,mode='constant',truncate=5);numer=gaussian_filter1d(tot,w/spacing,mode='constant',truncate=5,axis=0);lo,hi=v['C'][0],v['C'][-1]
   keep=(den>1e-10)&(grid>=lo-spacing)&(grid<=hi+spacing);cur=numer[keep]/den[keep,None]
   for h in H:
    if h==s:continue
    z=target[h];q=z['C'];read=np.column_stack([np.interp(q,grid[keep],v0) for v0 in cur.T]);dd=np.maximum.reduce([np.zeros_like(q),lo-q,q-hi])
    for op in ['C','CL']:
     diff=((z['b']-read[:,2])/.8)**2+((z['drop']-read[:,3])/.8)**2 if op=='CL' else 0.
     source_curve[s,h,w,op]=read[:,:2],-.5*((dd/120.)**2+diff)
 def ref(S,h,op):
  pairs=[source_curve[s,h,*op] for s in S]
  V=np.stack([z[0] for z in pairs]);w=softmax(np.stack([z[1] for z in pairs]),axis=0)
  return np.sum(V*w[:,:,None],axis=0)
 def r(h,p):return np.sqrt(np.mean((p-target[h]['y'])**2,axis=0))
 bank={}
 def trees(S):
  S=tuple(sorted(S))
  if S not in bank:
   ids=[h for h in H if h not in S]
   prev=np.cumsum([0]+[len(target[h]['t']) for h in ids])
   y=np.concatenate([target[h]['y'] for h in S]);wt=np.concatenate([np.repeat(len(y)/(len(S)*len(target[h]['t'])),len(target[h]['t'])) for h in S])
   fits={}
   for k in ['tree','oxy']:
    X=np.concatenate([target[h][k] for h in S]);Xt=np.concatenate([target[h][k] for h in ids]);p=np.maximum(0.,impl.legacy.fit_hgb(X,y,Xt,weight=wt))
    for j,h in enumerate(ids):fits[h,k]=p[prev[j]:prev[j+1]]
   bank[S]=fits
  return bank[S]
 protocols=[('full',[s for s in H if s!=h],[h]) for h in H]
 if start==60:
  protocols.extend((a+'>'+b,[s for s in H if s[:2]==a],[h for h in H if h[:2]==b]) for a,b in [('6B','6C'),('6C','6B')])
 rows=[]
 for tag,S,Te in protocols:
  groups=np.concatenate([target[h]['group'] for h in S]);inn=[(np.unique(groups[a]),np.unique(groups[b])) for a,b in GroupKFold(3).split(groups,groups=groups)]
  vals={o:[] for o in opts};scale=[]
  for A,V in inn:
   ib=trees(A)
   for h in V:
    scale.append(r(h,ib[h,'tree']))
    for opt in opts:vals[opt].append(r(h,ref(A,h,opt)))
  scale=np.mean(scale,axis=0)
  oc={name:min([o for o in opts if name=='CL' or o[1]=='C'],key=lambda o:np.mean(np.mean(vals[o],axis=0)/scale)) for name in ['C','CL']}
  preds=trees(S);seen=np.array([qearly[s] for s in S])
  for h in Te:
   hgb=preds[h,'tree'];oxy=preds[h,'oxy'];b=target[h];y=b['y'];tm=b['t'];rs=ref(S,h,oc['CL']);c0=ref(S,h,oc['C'])
   mix=.5*(hgb+rs);mu=.5*(oxy+c0);flag=(qearly[h]<.8*seen.min()) or (qearly[h]>1.2*seen.max())
   # Oxygen-rate extrapolation becomes observable after ten seconds of history.
   gate=(b['time_origin']>=10)&flag;guard=np.where(gate[:,None],hgb,mix)
   for name,p in [('oxytree',oxy),('oxymix',mu),('lighttree',hgb),('lightref',rs),('lightmix',mix),('guard',guard)]:
    for quality,keep in [('complete',np.ones(len(tm),bool)),('tails_omitted',tm<cutoffs.get(h,np.inf))]:
     yy=y[keep];pp=p[keep];t=tm[keep];er=np.sqrt(np.mean((pp-yy)**2,axis=0))
     v=np.trapezoid(pp-yy,t,axis=0)/np.trapezoid(yy,t,axis=0)
     de=[np.sqrt(np.mean(((pp[j:]-pp[:-j])-(yy[j:]-yy[:-j]))**2,axis=0)) for j in [10,40]]
     rows.append((lead,start,tag,h,name,quality,flag,int(sum(gate)),*er,*abs(v),*v,*de[0],*de[1]))
 return rows
rows=[];start_time=time.perf_counter()
with threadpool_limits(limits=2):
 for lead,start in [(0,0)]+[(h,60) for h in [0,10,20,30,40,50,60]]:
  rows.extend(study(lead,start));print('completed',lead,start,'elapsed',round(time.perf_counter()-start_time),flush=True)
f=pd.DataFrame(rows,columns='H start tag h model quality flagged flag_rows CO2 CO vol2 vol1 signed2 signed1 D5_2 D5_1 D20_2 D20_1'.split())
p=f[f.quality=='complete'].groupby(['H','start','tag','model'])[['CO2','CO','vol2','vol1','D5_2','D5_1','D20_2','D20_1']].mean()
print('macros full record',p.loc[0,0,'full'].round(5).to_string())
print('domain H0',p.loc[0,60].round(4).to_string())
print('horizons',p.reset_index().query("start==60 and tag=='full' and model in ['guard','lightmix','oxymix']").set_index(['H','model'])[['CO2','CO','vol2','vol1']].round(4).to_string())
print('ordinary/masked rows sensitivity full H0',f[(f.H==0)&(f.start==0)&(f.tag=='full')].groupby(['model','quality'])[['CO2','CO','vol2','vol1']].mean().round(4).to_string())
print('perheat lightmix and guard',f[(f.H==0)&(f.start==0)&(f.quality=='complete')&f.model.isin(['lightmix','guard','oxymix'])].loc[:,['h','model','flagged','flag_rows','CO2','CO','signed2','signed1']].round(4).to_string(index=False))
assert np.allclose(p.loc[(0,0,'full','lightmix'),['CO2','CO']],[2.00428,5.77666],atol=1.e-4)
