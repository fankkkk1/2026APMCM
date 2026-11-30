from pathlib import Path
import sys,numpy as np,pandas as pd,time,itertools
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path('competition/research/b_deep5h_20261126/src')))
from common import load_heats
from q1_gain import rolling_stats as base
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import median_filter
heats=load_heats();rng=np.random.default_rng(20261127);start=time.perf_counter()
def window(a,width,mode):
 v=np.pad(a,((width//2,width//2),(0,0)),mode=mode) if mode!='valid' else np.pad(a,((width//2,width//2),(0,0)),mode='constant',constant_values=np.nan)
 return sliding_window_view(v,width,axis=0)
def med(v):
 ok=np.any(np.isfinite(v),axis=-1)
 return np.nanmedian(np.where(ok[...,None],v,0),axis=-1),ok
def temp(a,mode,need_mad=True):
 v=window(a,31,mode);me=np.empty_like(a);sd=np.empty_like(a);ok=np.empty(a.shape,bool)
 for s in range(0,a.shape[1],96):
  v1=v[:,s:s+96];m,o=med(v1);me[:,s:s+96]=m;ok[:,s:s+96]=o
  if need_mad:sd[:,s:s+96]=med(abs(v1-m[...,None]))[0]
 return me,sd,ok
def method(raw,mode):
 L=np.log1p(raw);cap=raw==65535;L[cap]=np.nan
 m,_,ok=temp(L,mode,False);gain,gok=med(np.where(ok,L-m,np.nan));gain=np.where(gok,gain,0)
 R=L-gain[:,None];m,mad,ok=temp(R,mode);zt=np.nan_to_num((R-m)/np.maximum(1.4826*mad,.005))
 wm,wd,wok=base(R,7,1);zw=np.nan_to_num((R-wm)/np.maximum(1.4826*wd,.005))
 pad=np.pad(zt,((0,0),(2,2)));support=np.zeros(raw.shape,dtype='int8')
 for off in [-2,-1,1,2]:
  ngh=pad[:,2+off:2+off+raw.shape[1]]
  support+=(zt*ngh>0)&(abs(ngh)>=3)
 broad=(abs(zt)>6).mean(axis=1)>=.25
 mask=(abs(zt)>6)&(abs(zw)>6)&ok&wok&~cap&~broad[:,None]&(support<2)
 repair=np.where(mask,np.clip(np.expm1(m+gain[:,None]),0,65535),raw)
 return mask,repair
def choose(raw,area,length,n=16):
 eleg=(raw>100)&(raw<15000);eleg[:,:3]=False;eleg[:,-3:]=False;ridx=np.array(list(area))
 pos=[]
 for _ in range(3000):
  r=rng.choice(ridx);c=rng.integers(4,raw.shape[1]-4)
  if r+length>len(raw) or not eleg[r:r+length,c].all():continue
  if any(abs(c-cc)<6 and abs(r-rr)<length+8 for rr,cc in pos):continue
  pos.append((r,c))
  if len(pos)>=n:break
 return pos
rows=[];aud=[];M=['edge','valid','reflect']
for h in heats:
 raw0=h['intensity'];n=len(raw0)
 cases=[('head',0,range(0,15)),('tail',n-91,range(76,91)),('int25',round(.25*(n-1))-45,range(31,60)),('int50',round(.5*(n-1))-45,range(31,60)),('int75',round(.75*(n-1))-45,range(31,60))]
 for tag,left,area in cases:
  raw=raw0[left:left+91];stage='boundary' if tag in ('head','tail') else 'interior'
  safe=np.zeros(len(raw),bool);safe[list(area)]=True
  old={mode:method(raw,mode)[0] for mode in M}
  for length in [1,3,5]:
   legal=[r for r in area if r+length-1<=max(area)]
   points=choose(raw,legal,length);assert len(points)>=10
   for fac in [.5,1.5,2.5]:
    damaged=raw.copy();A=np.zeros(raw.shape,bool)
    for r,c in points:A[r:r+length,c]=True;damaged[r:r+length,c]=np.rint(fac*raw[r:r+length,c])
    assert not np.any(damaged[A]>=65535)
    for mode in M:
     hit,out=method(damaged,mode);assessed=hit[A];new=(hit&~old[mode]&~A)&safe[:,None]
     rows.append((h['heat'],tag,stage,length,fac,mode,int(A.sum()),int(assessed.sum()),int(new.sum()),np.sum((out[A]-raw[A])**2),np.sum((damaged[A]-raw[A])**2)))
 print('matched screens complete',h['heat'],'elapsed seconds',round(time.perf_counter()-start),flush=True)
f=pd.DataFrame(rows,columns=['heat','location','stage','length','factor','rule','n','hit','off','recovery','raw'])
p=f.groupby(['heat','stage','length','factor','rule'])[['n','hit','off','recovery','raw']].sum()
p=p.assign(recall=p.hit/p.n,recovery_ratio=np.sqrt(p.recovery/p.raw))
print('HEAT EQUAL individual-channel recall',p.groupby(['stage','length','factor','rule']).recall.mean().unstack().round(4).to_string())
print('HEAT EQUAL recovery RMSE / unprocessed RMSE',p.groupby(['stage','length','factor','rule']).recovery_ratio.mean().unstack().round(4).to_string())
print('off-injection new candidate counts',f.groupby(['stage','rule']).off.sum().unstack().to_string())
print('min/max injected nodes per matched case',f.n.min(),f.n.max(),'heat count',f.heat.nunique(),flush=True)
