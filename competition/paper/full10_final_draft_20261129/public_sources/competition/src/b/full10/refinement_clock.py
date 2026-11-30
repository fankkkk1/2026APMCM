"""Expanded progress-clock grid on common, sufficient-history receiver support.

Reuses the already checked first-hit inverse and instantaneous optical mapping.
No early samples are clamped to the first observed source frame.
"""
import argparse
import time
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.cross_decomposition import PLSRegression
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from transport_clock_study import assemble,source_time,optical_state,sample_available_state
from refinement_common import load_heats,output_dir,save,digest,metrics,quality_mask

CANDIDATES=[(t,k) for t in [0.,10.,20.,30.] for k in [0.,50.,100.,150.,250.,400.]]
PLS_NUMERIC={'max_iter':2000,'tol':1e-6}
FIT_DIAGNOSTICS={'fits':0,'maximum_iterations_observed':0}


def fit_pls(x,y,components):
    model=PLSRegression(n_components=components,scale=True,**PLS_NUMERIC)
    with warnings.catch_warnings():
        warnings.simplefilter('error',ConvergenceWarning)
        model.fit(x,y)
    if not np.isfinite(model.coef_).all():
        raise ValueError('Nonfinite PLS coefficients')
    FIT_DIAGNOSTICS['fits']+=1
    FIT_DIAGNOSTICS['maximum_iterations_observed']=max(
        FIT_DIAGNOSTICS['maximum_iterations_observed'],max(model.n_iter_))
    return model


def smoke():
    h=next(h for h in load_heats() if h['heat']=='6C02059');cut=600
    b={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    b['oxygen_m3'][cut+1:]+=10000;b['intensity'][cut+1:]+=100000
    sa,sb=optical_state(h),optical_state(b);errors=[]
    for candidate in [(0.,0.),(30.,400.)]:
        a,c=source_time(h,*candidate),source_time(b,*candidate)
        valid=np.isfinite(a)&np.isfinite(c)&(np.arange(len(a))<=cut)&(a>=10)
        assert valid.any() and np.array_equal(a[valid],c[valid])
        xa=sample_available_state(h['time_s'],sa,a[valid],h['time_s'][valid])
        xb=sample_available_state(b['time_s'],sb,c[valid],b['time_s'][valid])
        assert np.array_equal(xa,xb)
        errors.append(dict(tau0=candidate[0],k=candidate[1],n=int(valid.sum()),max_abs_change=0.))
    print(dict(status='PASS',candidates=len(CANDIDATES),checks=errors,code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    started=time.perf_counter();heats=load_heats()
    all_x,y,groups,v,us,support=assemble(heats,CANDIDATES)
    save(out/'design.json',dict(candidates=CANDIDATES,PLS_components=8,PLS_numeric=PLS_NUMERIC,
        loss='Inner equal-heat mean absolute error scaled by inner-training gas SD',
        support='All 24 candidates have observed source history >=10s; no first-frame clamping',
        families='Same instantaneous PLS forward calibration as previous run; grid/support changed',
        code_sha256=digest(__file__),helper_sha256=digest(Path(__file__).with_name('transport_clock_study.py'))))
    save(out/'common_support.json',support);rows=[];predictions=[];choices=[]
    for held in np.unique(groups):
        test=groups==held;train=~test;gt=groups[train];yt=y[train]
        folds=list(GroupKFold(3).split(yt,yt,gt));scores=[]
        for candidate,x in all_x.items():
            xt=x[train];values=[]
            for fit,valid in folds:
                m=fit_pls(xt[fit],yt[fit],8);p=np.maximum(m.predict(xt[valid]),0)
                scale=np.maximum(yt[fit].std(axis=0,ddof=1),.01)
                for group in np.unique(gt[valid]):
                    mask=gt[valid]==group;values.append(float(np.mean(np.abs(p[mask]-yt[valid][mask])/scale)))
            scores.append(dict(tau0_s=candidate[0],k_m3=candidate[1],inner_macro_scaled_mae=float(np.mean(values))))
        best=min(scores,key=lambda r:(r['inner_macro_scaled_mae'],r['tau0_s'],r['k_m3']))
        chosen=(best['tau0_s'],best['k_m3']);near=[r for r in scores if r['inner_macro_scaled_mae']<=1.05*best['inner_macro_scaled_mae']]
        for label,candidate in [('zero_clock',(0.,0.)),('selected_clock',chosen)]:
            x=all_x[candidate];m=fit_pls(x[train],y[train],8);p=m.predict(x[test]);q=quality_mask(held,v[test])
            for evaluation,mask in [('full',np.ones(test.sum(),dtype=bool)),('quality_masked',q)]:
                for score in metrics(y[test][mask],p[mask],v[test][mask]):
                    rows.append(dict(heat=held,model=label,tau0_s=candidate[0],k_m3=candidate[1],evaluation=evaluation,**score))
            predictions.append(pd.DataFrame(dict(heat=held,model=label,tau0_s=candidate[0],k_m3=candidate[1],
                receipt_time_s=v[test],source_time_s=us[candidate][test],co2_true=y[test,0],co_true=y[test,1],
                co2_pred_raw=p[:,0],co_pred_raw=p[:,1],quality_keep=q)))
        choices.append(dict(heat=held,selected=best,near_optimal=near,all_candidates=scores,
                            training_heats=sorted(set(groups[train]))))
        pd.DataFrame(rows).to_csv(out/'per_heat_metrics.csv',index=False);save(out/'choices.json',choices)
        print(dict(heat=held,selected=best,near_count=len(near)),flush=True)
    pd.concat(predictions,ignore_index=True).to_csv(out/'oof_predictions.csv',index=False)
    pd.DataFrame(rows).groupby(['model','evaluation','gas'],as_index=False)[['mae','rmse','r2','absolute_relative_volume_error']].mean().to_csv(out/'macro_metrics.csv',index=False)
    save(out/'run.json',dict(status='complete',seconds=time.perf_counter()-started,PLS_fit_diagnostics=FIT_DIAGNOSTICS,
        code_sha256=digest(__file__),scope='Expanded-grid receiver consistency, not independent physical-delay/source-flow truth'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','evaluate']);p.add_argument('--output');a=p.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        else:evaluate(output_dir(a.output))
