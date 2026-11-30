"""Shared data contracts for the second B-problem development study.

Run with the project interpreter and -B. This module never draws figures.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
from feasibility import load_heats, ROOT

LOG=ROOT/'competition/logs/repro/b_full10_20261126'
OLD=ROOT/'competition/logs/repro/b_preparation_20261126'
SEED=20261126
DT=.5
TF=[0.,5.,15.,60.]
HGB=dict(max_iter=150,learning_rate=.05,max_leaf_nodes=7,
         min_samples_leaf=50,l2_regularization=1.,early_stopping=False,
         random_state=SEED)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path,value):
    def default(v):
        if isinstance(v,np.ndarray):return v.tolist()
        if isinstance(v,np.generic):return v.item()
        raise TypeError(type(v).__name__)
    Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2,
                                    allow_nan=False,default=default),encoding='utf-8')


def output_dir(name):
    if not name or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_' for c in name):
        raise ValueError('Use a new lowercase run identifier')
    p=LOG/name;p.mkdir(exist_ok=False)
    return p


def quality_mask(heat,t):
    cut={'6C02057':376.,'6C02059':717.5}.get(heat,np.inf)
    return np.asarray(t)<cut


def ema(x,tau):
    x=np.asarray(x,dtype=np.float64)
    if tau==0:return x.copy()
    if tau<0 or not len(x):raise ValueError('Invalid EMA input')
    a=1-np.exp(-DT/tau);out=np.empty_like(x);out[0]=x[0]
    for i in range(1,len(x)):out[i]=out[i-1]+a*(x[i]-out[i-1])
    return out


def band_weights(w,lo,hi):
    """Exact average of the native piecewise-linear spectrum on [lo,hi]."""
    w=np.asarray(w,dtype=float)
    if np.any(np.diff(w)<=0) or lo<w[0] or hi>w[-1] or hi<=lo:
        raise ValueError('Invalid/non-overlapping wavelength coordinates')
    knots=np.r_[lo,w[(w>lo)&(w<hi)],hi]
    d=np.diff(knots)
    tw=np.r_[d[0]/2,(d[:-1]+d[1:])/2,d[-1]/2]/(hi-lo)
    right=np.clip(np.searchsorted(w,knots,side='left'),1,len(w)-1)
    left=right-1;f=(knots-w[left])/(w[right]-w[left])
    weights=np.zeros(len(w))
    np.add.at(weights,left,tw*(1-f));np.add.at(weights,right,tw*f)
    if not np.isclose(weights.sum(),1,atol=1e-12,rtol=0):
        raise AssertionError('Spectral quadrature changed units')
    return weights


def optical_states(heat):
    w=heat['wavelength_nm'];raw=heat['intensity']
    edges=np.r_[np.arange(341.,1013.1,16.),1023.]
    bands=list(zip(edges[:-1],edges[1:]))+[(341.,1023.),(764.,772.),
              (586.,592.),(450.,550.),(800.,900.)]
    weights=np.column_stack([band_weights(w,*b) for b in bands])
    means=raw@weights
    if np.any(means<0) or not np.isfinite(means).all():raise ValueError('Invalid radiance')
    boxes=np.log1p(means[:,:43]);ell=np.log1p(means[:,43])
    kn=np.log1p(means[:,44])-np.log1p(means[:,45])
    color=np.log1p(means[:,47])-np.log1p(means[:,46])
    base=np.column_stack([boxes,ell,kn,color])
    sat=np.column_stack([np.mean(raw[:,(w>=a)&(w<=b)]==65535,axis=1)
                         for a,b in [(341,1023),(764,772),(586,592)]])
    shared=np.column_stack([ell,ema(ell,60),ell-np.maximum.accumulate(ell),sat])
    states={}
    for tf in TF:
        z=ema(base,tf);m=z[:,:43].mean(axis=1,keepdims=True)
        states[tf]=np.column_stack([z[:,:43]-m,m,z[:,:43].std(axis=1),
                                   z[:,43:],shared]).astype(np.float32)
        if states[tf].shape!=(len(raw),54):raise AssertionError('Feature order drift')
    return states


def process_state(heat):
    t=heat['time_s'];c=heat['oxygen_m3'];i=np.arange(len(t));q=[]
    for width in [4.,10.]:
        before=np.maximum(i-round(width/DT),0);span=t-t[before]
        q.append(np.divide(c-c[before],span,out=np.zeros_like(c),where=span>0)/10)
    base=np.column_stack([t/100,c/1000,*q])
    return np.column_stack([base[np.maximum(i-round(lag/DT),0)]
                            for lag in [0.,2.,5.,10.]]).astype(np.float32)


def prepare(heats):
    return ({h['heat']:optical_states(h) for h in heats},
            {h['heat']:process_state(h) for h in heats})


def assemble(heats,optical,process,budget,tf,H,common=False):
    offset=round(H/DT)
    if abs(offset*DT-H)>1e-10:raise ValueError('H must lie on time grid')
    xs=[];ys=[];gs=[];orig=[];receipts=[];qm=[]
    for h in heats:
        n=len(h['time_s']);target=np.arange(max(offset,120 if common else 0),n)
        origin=target-offset;key=h['heat']
        if budget=='optical':x=optical[key][tf]
        elif budget=='fusion':x=np.column_stack([optical[key][tf],process[key]])
        elif budget=='process':x=process[key]
        elif budget=='oxygen':x=h['oxygen_m3'][:,None]/1000
        else:raise ValueError(budget)
        xs.append(x[origin]);ys.append(h['gas'][target]);gs.extend([key]*len(target))
        orig.extend(h['time_s'][origin]);receipts.extend(h['time_s'][target])
        qm.extend(quality_mask(key,h['time_s'][target]))
    return (np.concatenate(xs),np.concatenate(ys),np.array(gs),np.array(orig),
            np.array(receipts),np.array(qm,dtype=bool))


def integrate_segments(t,x):
    t=np.asarray(t);x=np.asarray(x)
    if len(t)<2:return 0.
    cuts=np.r_[0,np.flatnonzero(np.diff(t)>DT+1e-9)+1,len(t)]
    return float(sum(np.trapezoid(x[a:b],t[a:b]) for a,b in zip(cuts[:-1],cuts[1:])))


def metrics(y,raw,t):
    p=np.maximum(raw,0)
    if y.shape!=p.shape or not np.isfinite(p).all():raise AssertionError('Prediction contract')
    ans=[]
    for j,gas in enumerate(['CO2','CO']):
        e=p[:,j]-y[:,j];var=float(np.sum((y[:,j]-y[:,j].mean())**2))
        obs=integrate_segments(t,y[:,j]);pred=integrate_segments(t,p[:,j])
        ans.append(dict(gas=gas,n=len(y),mae=float(np.abs(e).mean()),
                        rmse=float(np.sqrt(np.mean(e*e))),r2=1-float(e@e)/var if var>0 else None,
                        negative_raw_fraction=float(np.mean(raw[:,j]<0)),
                        observed_volume_m3=obs,predicted_volume_m3=pred,
                        absolute_relative_volume_error=abs(pred-obs)/obs if obs>0 else None))
    return ans
