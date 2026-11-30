"""Leakage-free axis-block tests of local interpolation and censored log-rank8.

The low-rank candidate is our explicitly defined prototype, not a claim to
reproduce another implementation. Hidden flags never enter fit or projection.
"""
import argparse
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import interp1d,PchipInterpolator
from sklearn.utils.extmath import randomized_svd
from threadpoolctl import threadpool_limits
from refinement_common import SEED,load_heats,output_dir,save,digest

SAT=65535.


def decompose(obs,cap=SAT):
    obs=np.asarray(obs,dtype=float)
    if min(obs.shape)<=8:raise ValueError('insufficient_rank_support')
    if not np.isfinite(obs).all() or np.any(obs<0):raise ValueError('invalid_intensity')
    visible=np.minimum(obs,cap);sat=visible>=cap;valid=~sat
    if np.any(~valid.any(axis=0)):raise ValueError('unidentified_full_saturation_column')
    y=np.log1p(visible)
    b=np.array([np.median(row[ok]) if ok.any() else np.log1p(cap)
                for row,ok in zip(y,valid)])
    mu=np.nanmedian(np.where(valid,y-b[:,None],np.nan),axis=0)
    residual=y-b[:,None]-mu;filled=residual.copy();converged=not sat.any();change=0.
    for iteration in range(20):
        u,s,vt=randomized_svd(filled,n_components=8,n_oversamples=10,n_iter=3,random_state=SEED)
        A=u*s
        if not sat.any():break
        pred=A@vt;new=np.maximum(pred[sat],residual[sat])
        change=float(np.linalg.norm(new-filled[sat])/max(np.linalg.norm(filled[sat]),1.))
        filled[sat]=new
        if change<1e-5:converged=True;break
    return b,mu,A,vt,dict(iterations=iteration+1,converged=bool(converged),
        saturation_fill_relative_change=change,observed_saturated=int(sat.sum()))


def interpolate(x,values,query,method='linear',axis=0):
    if len(query) and (np.min(query)<x[0] or np.max(query)>x[-1]):
        raise ValueError('No extrapolation')
    if method=='PCHIP':return PchipInterpolator(x,values,axis=axis,extrapolate=False)(query)
    return interp1d(x,values,axis=axis,kind='linear',bounds_error=True)(query)


def reconstruct_hidden(h,axis,hidden,method):
    raw=h['intensity'];coordinate=h['time_s'] if axis=='time' else h['wavelength_nm']
    keep=np.ones(len(coordinate),dtype=bool);keep[hidden]=False
    # Slice away both values and their potential quality flags before any statistics.
    obs=raw[keep] if axis=='time' else raw[:,keep]
    if method in ['linear','PCHIP']:
        p=interpolate(coordinate[keep],obs,coordinate[hidden],method,0 if axis=='time' else 1)
        return p,dict(converged=True,iterations=0)
    b,mu,A,vt,info=decompose(obs)
    if axis=='time':
        bh=interpolate(coordinate[keep],b,coordinate[hidden])
        ah=interpolate(coordinate[keep],A,coordinate[hidden])
        y=bh[:,None]+mu+ah@vt
    else:
        muh=interpolate(coordinate[keep],mu,coordinate[hidden])
        vh=interpolate(coordinate[keep],vt,coordinate[hidden],axis=1)
        y=b[:,None]+muh+A@vh
    p=np.maximum(np.expm1(y),0)
    if not np.isfinite(p).all():raise ValueError('nonfinite_lowrank_prediction')
    return p,info


def full_censored(raw,cap=SAT):
    obs=np.minimum(raw,cap);b,mu,A,vt,info=decompose(obs,cap)
    pred=np.maximum(np.expm1(b[:,None]+mu+A@vt),0)
    # Constraint is on final visible saturated nodes, after the rank projection.
    sat=obs>=cap;pred[sat]=np.maximum(pred[sat],cap)
    if not np.isfinite(pred).all() or np.any(pred[sat]<cap):raise AssertionError('Final bound')
    return pred,info


def errors(y,p,mask=None):
    if mask is not None:y,p=y[mask],p[mask]
    if not y.size:return dict(n=0,relative_l2=None,mae=None,rmse=None)
    e=p-y;den=np.linalg.norm(y)
    return dict(n=int(y.size),relative_l2=float(np.linalg.norm(e)/den) if den else None,
                mae=float(np.abs(e).mean()),rmse=float(np.sqrt(np.mean(e*e))))


def cases(h):
    n,p=h['intensity'].shape
    for count in [2,4,10]:
        for fraction in [.2,.5,.8]:
            first=round((n-1)*fraction)-count//2
            yield 'original_protocol','time',f'n{count}_f{fraction}',np.arange(first,first+count)
    w=h['wavelength_nm']
    for center in [403,600,800]:
        mid=int(np.argmin(abs(w-center)))
        yield 'original_protocol','wavelength',f'center{center}',np.arange(mid-5,mid+5)
    # Same hidden indices as the supplied external blockmask script; actual
    # wavelength coordinates are retained here instead of column-number axes.
    rng=np.random.default_rng(100+h['attachment'])
    for length in [1,20]:
        starts=np.arange(30,n-30-length,length+10)
        picked=rng.choice(starts,size=min(max(1,int(.1*n/length)),len(starts)),replace=False)
        mask=np.zeros(n,dtype=bool)
        for st in picked:mask[st:st+length]=True
        yield 'external_indices_real_axes','time',f'block{length}',np.flatnonzero(mask)
    starts=np.arange(20,p-110,110);picked=rng.choice(starts,size=2,replace=False)
    mask=np.zeros(p,dtype=bool)
    for st in picked:mask[st:st+90]=True
    yield 'external_indices_real_axes','wavelength','two90channels',np.flatnonzero(mask)


def smoke():
    h=next(x for x in load_heats() if x['heat']=='6B03205')
    hidden=np.arange(600,604);p,info=reconstruct_hidden(h,'time',hidden,'log_rank8')
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    changed['intensity'][hidden]=SAT
    q,_=reconstruct_hidden(changed,'time',hidden,'log_rank8')
    assert np.array_equal(p,q)
    hidden_w=np.arange(800,810);p2,_=reconstruct_hidden(h,'wavelength',hidden_w,'log_rank8')
    changed['intensity']=h['intensity'].copy();changed['intensity'][:,hidden_w]=SAT
    q2,_=reconstruct_hidden(changed,'wavelength',hidden_w,'log_rank8')
    assert np.array_equal(p2,q2)
    raw=h['intensity'][::20,::10].astype(float);cap=raw.max()*.5
    capped,inf=full_censored(raw,cap);mask=raw>=cap
    assert np.all(capped[mask]>=cap) and capped.min()>=0
    failure=None
    try:decompose(np.full((20,12),SAT))
    except ValueError as e:failure=str(e)
    assert failure=='unidentified_full_saturation_column'
    print(dict(status='PASS',time_hidden_mutation_error=float(np.max(abs(p-q))),
        wave_hidden_mutation_error=float(np.max(abs(p2-q2))),rank_info=info,
        final_bound_min_margin=float(np.min(capped[mask]-cap)),
        constructed_full_column_failure=failure,code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    started=time.perf_counter();rows=[];diagnostics=[]
    for h in load_heats():
        raw=h['intensity']
        for protocol,axis,label,hidden in cases(h):
            truth=raw[hidden] if axis=='time' else raw[:,hidden]
            for method in ['linear','PCHIP','log_rank8']:
                try:
                    pred,info=reconstruct_hidden(h,axis,hidden,method);failure=None
                except ValueError as e:
                    failure=str(e);info=dict(converged=False)
                diagnostics.append(dict(heat=h['heat'],protocol=protocol,axis=axis,case=label,
                                        method=method,failure=failure,**info))
                for scored in ['all_observed','uncensored_observed']:
                    values=errors(truth,pred,None if scored=='all_observed' else truth<SAT) if failure is None else {}
                    rows.append(dict(heat=h['heat'],protocol=protocol,axis=axis,case=label,
                        method=method,scored=scored,success=failure is None,
                        **values))
        print('Q1 heat complete',h['heat'],flush=True)
        pd.DataFrame(rows).to_csv(out/'block_errors.csv',index=False);save(out/'fit_diagnostics.json',diagnostics)
    table=pd.DataFrame(rows)
    perheat=table.groupby(['heat','protocol','axis','method','scored'],as_index=False).agg(
        relative_l2=('relative_l2','mean'),mae=('mae','mean'),rmse=('rmse','mean'),
        cases=('case','count'),successful_cases=('success','sum'))
    perheat.to_csv(out/'per_heat_metrics.csv',index=False)
    perheat.groupby(['protocol','axis','method','scored'],as_index=False)[['relative_l2','mae','rmse']].mean().to_csv(out/'macro_metrics.csv',index=False)
    pseudo=[]
    for h in load_heats():
        if h['attachment'] not in [1,3]:continue
        for fraction in [.35,.5]:
            raw=h['intensity'];cap=float(raw.max()*fraction);pred,info=full_censored(raw,cap)
            mask=raw>=cap
            pseudo.append(dict(heat=h['heat'],fraction=fraction,cap=cap,
                clipped_only_relative_l2=errors(raw,pred,mask)['relative_l2'],
                direct_cap_relative_l2=errors(raw,np.minimum(raw,cap),mask)['relative_l2'],
                final_bound_violation_count=int(np.sum(pred[mask]<cap)),**info))
    save(out/'artificial_clipping.json',pseudo)
    save(out/'run.json',dict(status='complete_with_solver_diagnostics',seconds=time.perf_counter()-started,
        code_sha256=digest(__file__),unconverged_fits=sum(not d['converged'] for d in diagnostics),
        scope='Observed block reconstruction, not known clean-signal accuracy; cap reconstructions remain model-dependent'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','evaluate']);p.add_argument('--output');a=p.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        else:evaluate(output_dir(a.output))
