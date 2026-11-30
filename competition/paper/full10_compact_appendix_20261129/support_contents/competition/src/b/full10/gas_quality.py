"""Conservative offline gas-impulse audit and local repair on retained inputs.

Persistent steps and long changed segments are retained. This rule identifies
model-based candidates, not physically known measurement errors.
"""
import numpy as np

def clean_gas(t,y,threshold=6.,floor=.05,max_points=5):
 t=np.asarray(t,dtype=float);y=np.asarray(y,dtype=float)
 if len(t)!=len(y) or len(y)<3 or np.any(np.diff(t)<=0):raise ValueError('Gas time/order contract')
 half=10;w=np.lib.stride_tricks.sliding_window_view(np.pad(y,(half,half),mode='edge'),2*half+1)
 med=np.median(w,axis=1);mad=np.median(np.abs(w-med[:,None]),axis=1)
 scale=np.maximum(1.4826*mad,floor);z=(y-med)/scale
 candidate=np.abs(z)>threshold
 starts=np.flatnonzero(candidate&~np.r_[False,candidate[:-1]])
 ends=np.flatnonzero(candidate&~np.r_[candidate[1:],False])+1
 result=y.copy();records=[];blocks=[]
 for a,b in zip(starts,ends):
  reason='retain: unsupported impulse';repair=False
  if a>0 and b<len(y) and b-a<=max_points and t[b]-t[a-1]<=3.+1e-9:
   before,after=y[a-1],y[b];amp=float(abs(np.median(y[a:b])-(before+after)/2))
   sign=np.sign(np.median(z[a:b]))
   # For a negative pulse, depth is computed as positive baseline minus value.
   depth=y[a:b]-max(before,after) if sign>0 else min(before,after)-y[a:b]
   if amp>0 and abs(after-before)<=.5*amp and np.all(depth>3*np.max(scale[a:b])):
    result[a:b]=np.interp(t[a:b],t[[a-1,b]],y[[a-1,b]])
    repair=True;reason='isolated_returning_impulse'
  blocks.append(dict(start_index=int(a),end_index_exclusive=int(b),points=int(b-a),repaired=repair,reason=reason))
  if repair:
   records.extend(dict(index=int(i),time_s=float(t[i]),original=float(y[i]),replacement=float(result[i]),robust_z=float(z[i]),reason=reason) for i in range(a,b))
 assert np.isfinite(result).all() and np.all(result>=0)
 return result,records,dict(candidate_points=int(candidate.sum()),candidate_blocks=len(blocks),repaired_points=len(records),blocks=blocks)

def verify():
 t=np.arange(100)*.5;base=np.r_[np.ones(50)*3,np.ones(50)*12]
 a,r,d=clean_gas(t,base);assert np.array_equal(a,base) and not r
 spike=base.copy();spike[20:22]=40;a,r,d=clean_gas(t,spike)
 assert np.array_equal(a,base) and len(r)==2
 dip=base.copy();dip[70:72]=0;a,r,d=clean_gas(t,dip)
 assert np.array_equal(a,base) and len(r)==2
 return dict(persistent_step_unchanged=True,positive_and_negative_two_frame_impulses_repaired=True)
