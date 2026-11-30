"""Fixed-origin onset prediction and retrospective FOPDT identifiability checks.

smoke prints to stdout only. evaluate saves a new development run. No figures.
"""
import argparse
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from threadpoolctl import threadpool_limits
from refinement_common import LOG,OLD,DT,load_heats,output_dir,save,digest


def early_q(h,origin):
    mask=h['time_s']<=origin;t=h['time_s'][mask];c=h['oxygen_m3'][mask]
    if len(t)<3 or np.ptp(t)<origin-1e-9 or not np.isfinite(c).all():
        raise ValueError('Insufficient early history')
    slope=float(np.linalg.lstsq(np.column_stack([np.ones(len(t)),t]),c,rcond=None)[0][1])
    if slope<=0:raise ValueError('Nonpositive early flow')
    return slope


def fit_event(q,t,model):
    if model=='constant':return np.array([t.mean(),0.])
    if model=='progress':return np.r_[0.,nnls((1/q)[:,None],t)[0][0]]
    if model=='offset_progress':return nnls(np.column_stack([np.ones(len(q)),1/q]),t)[0]
    raise ValueError(model)


def onset(heats):
    labeled=list(heats);events=[];predictions=[]
    for origin in [5.,10.,15.]:
        q=np.array([early_q(h,origin) for h in labeled])
        for th in [.5,1.,2.,3.,5.]:
            indices=[np.flatnonzero(h['gas'][:,0]>=th)[0] for h in labeled]
            t=np.array([h['time_s'][i] for h,i in zip(labeled,indices)])
            dc=np.array([h['oxygen_m3'][i]-h['oxygen_m3'][0] for h,i in zip(labeled,indices)])
            if np.any(t<=origin):raise AssertionError('Prediction origin is after event')
            for j,h in enumerate(labeled):
                events.append(dict(heat=h['heat'],origin_s=origin,threshold_m3_s=th,
                    onset_s=t[j],early_q_m3_s=q[j],onset_progress_m3=dc[j],
                    forbidden_event_derived_q=dc[j]/t[j]))
                train=np.arange(len(q))!=j
                for model in ['constant','progress','offset_progress']:
                    a,k=fit_event(q[train],t[train],model);prediction=a+k/q[j]
                    predictions.append(dict(heat=h['heat'],origin_s=origin,threshold_m3_s=th,
                        model=model,tau_on_s=a,k_on_m3=k,prediction_s=prediction,truth_s=t[j],
                        error_s=prediction-t[j],early_q_m3_s=q[j],
                        extrapolation=bool(q[j]<q[train].min() or q[j]>q[train].max()),
                        prediction_before_origin=bool(prediction<origin),
                        training_heats=';'.join(hh['heat'] for ii,hh in enumerate(labeled) if ii!=j)))
    return pd.DataFrame(events),pd.DataFrame(predictions)


def filtered_response(grid,input_time,input_q,tau,T):
    if grid[0]-tau<input_time[0] or grid[-1]-tau>input_time[-1]:
        raise ValueError('Insufficient known input history')
    u=np.interp(grid-tau,input_time,input_q)
    if T==0:return u
    a=np.exp(-DT/T);r=np.zeros(len(grid))
    for i in range(1,len(grid)):r[i]=a*r[i-1]+(1-a)*u[i-1]
    return r


def local_profile(h,flow):
    grid=np.arange(80.,220.+DT/2,DT);keep=grid>=100
    v=grid[keep];z=(v-100)/100;y=h['gas'][np.rint(v/DT).astype(int)]
    rows=[]
    for degree in [1,2]:
        trend=np.column_stack([z**d for d in range(degree+1)])
        base=trend@np.linalg.lstsq(trend,y,rcond=None)[0]
        base_mse=np.mean((base-y)**2,axis=0)
        for tau in np.arange(0.,80.1,5.):
            for T in [0.,2.,5.,10.,20.,40.,60.]:
                r=filtered_response(grid,flow.time_s.to_numpy(),flow.flow_m3_s.to_numpy(),tau,T)[keep]
                parts=[trend,r[:,None]/10]
                if T>0:parts.append(np.exp(-(v[:,None]-80)/T))
                M=np.column_stack(parts);coef,_,rank,s=np.linalg.lstsq(M,y,rcond=None)
                pred=M@coef;condition=float(s[0]/s[-1]) if s[-1]>0 else 1e300
                for j,gas in enumerate(['CO2','CO']):
                    mse=float(np.mean((pred[:,j]-y[:,j])**2))
                    rows.append(dict(heat=h['heat'],gas=gas,trend_degree=degree,
                        tau_loc_s=tau,T_m_s=T,mse=mse,baseline_mse=float(base_mse[j]),
                        gain_vs_trend=1-mse/base_mse[j] if base_mse[j]>0 else 0.,
                        K=coef[degree+1,j]/10,design_rank=int(rank),columns=M.shape[1],
                        condition=condition,negative_prediction_fraction=float(np.mean(pred[:,j]<0))))
    return rows


def smoke():
    heats=load_heats();h=next(x for x in heats if x['heat']=='6C02059')
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    changed['oxygen_m3'][21:]+=10000
    assert early_q(h,10)==early_q(changed,10)
    q=np.array([2.,4.,5.]);t=3+100/q
    coef=fit_event(q,t,'offset_progress')
    assert np.allclose(coef,[3,100],atol=1e-10,rtol=0)
    grid=np.arange(80.,220.5,.5);it=np.arange(0.,221,.5);iq=np.ones(len(it))*5
    r=filtered_response(grid,it,iq,20,10)
    expected=5*(1-np.exp(-(grid-80)/10))
    error=float(np.max(np.abs(r-expected)))
    assert error<1e-12
    assert np.array_equal(filtered_response(grid,it,iq,20,0),np.full(len(grid),5.))
    e,p=onset(heats)
    assert len(p)==450 and set(p.heat)==set(x['heat'] for x in heats)
    print(dict(status='PASS',fixed_origin_future_invariance=True,
               onset_constructed_fit=coef.tolist(),first_order_constant_input_max_error=error,
               onset_predictions=len(p),code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    start=time.perf_counter();heats=load_heats();events,pred=onset(heats)
    events.to_csv(out/'onset_events.csv',index=False);pred.to_csv(out/'onset_predictions.csv',index=False)
    summary=pred.assign(abs_error_s=np.abs(pred.error_s)).groupby(
        ['origin_s','threshold_m3_s','model'],as_index=False).agg(
        mae_s=('abs_error_s','mean'),max_abs_error_s=('abs_error_s','max'),
        extrapolated_heats=('extrapolation','sum'))
    summary.to_csv(out/'onset_macro.csv',index=False)
    flows=pd.read_csv(OLD/'oxygen_smoothing_cv_v1/selected_oxygen_signals.csv')
    rows=[]
    for h in heats:
        rows.extend(local_profile(h,flows[flows.heat==h['heat']]))
    table=pd.DataFrame(rows);table.to_csv(out/'local_profiles.csv',index=False)
    result=[]
    for (heat,gas,degree),part in table.groupby(['heat','gas','trend_degree']):
        best=part.loc[part.mse.idxmin()];near=part[part.mse<=best.mse*1.05]
        result.append(dict(heat=heat,gas=gas,trend_degree=int(degree),best_tau_s=float(best.tau_loc_s),
            best_T_s=float(best.T_m_s),mse=float(best.mse),gain_vs_trend=float(best.gain_vs_trend),
            near_tau_min=float(near.tau_loc_s.min()),near_tau_max=float(near.tau_loc_s.max()),
            near_T_min=float(near.T_m_s.min()),near_T_max=float(near.T_m_s.max()),near_count=len(near),
            best_condition=float(best.condition),K=float(best.K)))
    pd.DataFrame(result).to_csv(out/'local_profile_summary.csv',index=False)
    save(out/'run.json',dict(status='complete',seconds=time.perf_counter()-start,
        code_sha256=digest(__file__),common_sha256=digest(Path(__file__).with_name('refinement_common.py')),
        scope='Fixed-origin onset development and retrospective local identifiability; not physical delay truth'))
    print(summary[summary.origin_s==10].to_string(index=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','evaluate']);p.add_argument('--output')
    a=p.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        else:evaluate(output_dir(a.output))
