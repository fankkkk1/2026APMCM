"""Causal native-wavelength coarse spectra, nested heat selection and horizons.

No offline reconstructed spectra, future statistics, or blind labels are used.
smoke is read-only and prints a compact check. All figures are drawn in MATLAB.
"""
import argparse
import time
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.cross_decomposition import PLSRegression
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from refinement_common import (DT,TF,HGB,LOG,SEED,load_heats,output_dir,save,digest,
    optical_states,process_state,prepare,assemble,metrics,quality_mask,band_weights)


def fit_predict(family,x,y,test,k=None):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        if family=='PLS':
            m=PLSRegression(n_components=int(k),scale=True,max_iter=2000,tol=1e-6)
            m.fit(x,y);p=m.predict(test)
        else:
            p=np.empty((len(test),2))
            for j in range(2):
                m=HistGradientBoostingRegressor(**HGB);m.fit(x,y[:,j]);p[:,j]=m.predict(test)
    if not np.isfinite(p).all():raise AssertionError('Nonfinite model output')
    return p,[str(w.message) for w in caught]


def choose(family,data,train):
    first=next(iter(data.values()));_,y,g,*_=first
    yt,gt=y[train],g[train];folds=list(GroupKFold(3).split(yt,yt,gt));trials=[];notes=[]
    for tf,(x,*_) in data.items():
        xt=x[train]
        for k in ([4,8,12] if family=='PLS' else [None]):
            losses=[]
            for fit,valid in folds:
                p,ws=fit_predict(family,xt[fit],yt[fit],xt[valid],k);notes.extend(ws)
                scale=np.maximum(yt[fit].std(axis=0,ddof=1),.01);p=np.maximum(p,0)
                for group in np.unique(gt[valid]):
                    mask=gt[valid]==group
                    losses.append(float(np.mean(np.abs(p[mask]-yt[valid][mask])/scale)))
            trials.append(dict(Tf_s=float(tf),components=k,inner_macro_scaled_mae=float(np.mean(losses))))
    best=min(trials,key=lambda r:(r['inner_macro_scaled_mae'],r['components'] or 0,r['Tf_s']))
    return best,trials,notes


def add_result(rows,predictions,study,family,budget,H,held,tf,k,y,p,v,origin,qmask,training):
    for setting,mask in [('full',np.ones(len(y),dtype=bool)),('quality_masked',qmask)]:
        if not mask.any():raise AssertionError('Empty evaluation support')
        for score in metrics(y[mask],p[mask],v[mask]):
            rows.append(dict(study=study,family=family,budget=budget,horizon_s=H,
                             heat=held,Tf_s=tf,components=k,evaluation=setting,**score))
    predictions.append(pd.DataFrame(dict(study=study,family=family,budget=budget,
        heat=held,horizon_s=H,Tf_s=tf,origin_time_s=origin,target_time_s=v,
        co2_true=y[:,0],co_true=y[:,1],co2_pred_raw=p[:,0],co_pred_raw=p[:,1],
        co2_pred=np.maximum(p[:,0],0),co_pred=np.maximum(p[:,1],0),quality_keep=qmask,
        training_policy=training)))


def smoke():
    heats=load_heats();h=next(h for h in heats if h['heat']=='6C02059');cut=200
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    changed['intensity'][cut+1:]+=100000;changed['oxygen_m3'][cut+1:]+=10000
    prefix={k:v[:cut+1].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==len(h['time_s']) else v
            for k,v in h.items()}
    a,b,c=optical_states(h),optical_states(changed),optical_states(prefix)
    errors=[]
    for tf in TF:
        e=max(float(np.max(np.abs(a[tf][:cut+1]-b[tf][:cut+1]))),
              float(np.max(np.abs(a[tf][:cut+1]-c[tf]))))
        assert e==0;errors.append(dict(Tf_s=tf,prefix_max_abs=e))
    assert np.array_equal(process_state(h)[:cut+1],process_state(changed)[:cut+1])
    w=h['wavelength_nm'];weights=band_weights(w,450,550)
    assert abs(weights@np.ones(len(w))-1)<1e-12
    assert abs(weights@w-500)<1e-10
    opt,proc=prepare(heats)
    data=assemble(heats,opt,proc,'optical',5,20)
    x,y,g,o,v,q=data;test=g=='6C02059';train=~test
    assert '6B03205' in set(g) and np.allclose(v-o,20,atol=1e-12,rtol=0)
    p,notes=fit_predict('PLS',x[train],y[train],x[test],8)
    if notes:raise RuntimeError(notes)
    p_hgb,notes=fit_predict('HGB',x[train],y[train],x[test])
    if notes:raise RuntimeError(notes)
    assert int(sum(quality_mask(hh['heat'],hh['time_s']).sum() for hh in heats))==13446
    print(dict(status='PASS',causal_checks=errors,dimension=54,
        quadrature_linear_function_mean=weights@w,training_heats=sorted(set(g[train])),
        held_out='6C02059',horizon_s=20,metrics=metrics(y[test],p,v[test]),
        hgb_metrics=metrics(y[test],p_hgb,v[test]),
        code_sha256=digest(__file__)),flush=True)


def evaluate(out,horizons):
    start=time.perf_counter();heats=load_heats();opt,proc=prepare(heats)
    save(out/'design.json',dict(code_sha256=digest(__file__),common_sha256=digest(Path(__file__).with_name('refinement_common.py')),
        horizons=horizons,filters=TF,HGB=HGB,PLS_components=[4,8,12],seed=SEED,
        primary_labels='raw recorded receiver gas; no tail deletion in primary training',
        information_budgets=['optical','oxygen','process','fusion'],
        targets='full paired support separately per H; common receipt horizon scan is a distinct study',
        sample_weighting='training rows equal; model selection and reported macro metrics equal by heat',
        quality_mask='manual sensitivity at target t>=376 for 6C02057; t>=717.5 for 6C02059'))
    rows=[];predictions=[];choices=[];all_notes=[]
    for H in horizons:
        for budget in ['oxygen','process','optical','fusion']:
            tfs=TF if budget in ['optical','fusion'] else [0.]
            data={tf:assemble(heats,opt,proc,budget,tf,H) for tf in tfs}
            _,y,g,o,v,q=next(iter(data.values()))
            for held in np.unique(g):
                test=g==held;train=~test
                for family in (['PLS','HGB'] if budget in ['optical','fusion'] else ['HGB']):
                    started=time.perf_counter()
                    if budget in ['optical','fusion']:
                        best,trials,notes=choose(family,data,train);all_notes.extend(notes)
                    else:best=dict(Tf_s=0.,components=None);trials=[]
                    tf,k=best['Tf_s'],best['components'];x=data[tf][0]
                    p,notes=fit_predict(family,x[train],y[train],x[test],k);all_notes.extend(notes)
                    add_result(rows,predictions,'main_full_support',family,budget,H,held,tf,k,
                               y[test],p,v[test],o[test],q[test],'full')
                    choices.append(dict(heat=held,horizon_s=H,budget=budget,family=family,
                        selected=best,trials=trials,training_heats=sorted(set(g[train])),
                        seconds=time.perf_counter()-started))
                    # Freeze hyperparameters to isolate deletion rather than optimize to a new score.
                    if H==0 and family=='HGB' and budget in ['process','fusion']:
                        p2,notes=fit_predict(family,x[train&q],y[train&q],x[test],k);all_notes.extend(notes)
                        add_result(rows,predictions,'masked_training_frozen_params',family,budget,H,held,tf,k,
                            y[test],p2,v[test],o[test],q[test],'quality_masked')
                    pd.DataFrame(rows).to_csv(out/'per_heat_metrics.csv',index=False)
                    save(out/'choices.json',choices)
                    print(dict(event='outer',H=H,budget=budget,family=family,heat=held,Tf=tf,k=k,
                               seconds=time.perf_counter()-started),flush=True)
    pd.concat(predictions,ignore_index=True).to_csv(out/'oof_predictions.csv',index=False)
    aggregate(rows,out)
    save(out/'run.json',dict(status='complete' if not all_notes else 'warnings_need_review',
        seconds=time.perf_counter()-start,warnings=sorted(set(all_notes)),code_sha256=digest(__file__),
        scope='Predeclared nested development comparison; ten labeled heats in this update; nine had prior repeated development; not untouched final test'))
    if all_notes:print('WARNINGS',sorted(set(all_notes)),flush=True)


def aggregate(rows,out):
    table=pd.DataFrame(rows)
    keys=['study','family','budget','horizon_s','evaluation']
    macro=table.groupby(keys+['gas'],as_index=False).agg(
        mae=('mae','mean'),rmse=('rmse','mean'),r2=('r2','mean'),
        worst_rmse=('rmse','max'),absolute_relative_volume_error=('absolute_relative_volume_error','mean'),
        heats=('heat','nunique'),n=('n','sum'))
    macro.to_csv(out/'macro_metrics.csv',index=False)


def horizon(out,source):
    start=time.perf_counter();heats=load_heats();opt,proc=prepare(heats)
    choices=__import__('json').loads((LOG/source/'choices.json').read_text(encoding='utf-8'))
    lookup={(c['heat'],c['budget']):c['selected'] for c in choices if c['family']=='HGB' and c['horizon_s']==0}
    rows=[];predictions=[];notes=[];baseline_reference={}
    for H in [0,10,20,30,40,60]:
        for budget in ['optical','process','fusion']:
            for held in sorted(h['heat'] for h in heats):
                selected=lookup[held,budget];tf=selected['Tf_s']
                x,y,g,o,v,q=assemble(heats,opt,proc,budget,tf,H,common=True)
                test=g==held;train=~test
                p,ws=fit_predict('HGB',x[train],y[train],x[test]);notes.extend(ws)
                add_result(rows,predictions,'common_target_horizon_H0_filter','HGB',budget,H,held,tf,None,
                    y[test],p,v[test],o[test],q[test],'full')
                if budget=='process':
                    mu=y[train].mean(axis=0);base=np.tile(mu,(test.sum(),1))
                    scores=metrics(y[test],base,v[test])
                    vals=[s['rmse'] for s in scores]
                    if H==0:baseline_reference[held]=vals
                    else:assert np.allclose(vals,baseline_reference[held],rtol=0,atol=1e-12)
                    add_result(rows,predictions,'common_target_horizon_H0_filter','mean','training_mean',H,held,0,None,
                        y[test],base,v[test],o[test],q[test],'full')
        print('common-receipt horizon complete',H,flush=True)
    pd.DataFrame(rows).to_csv(out/'per_heat_metrics.csv',index=False)
    pd.concat(predictions,ignore_index=True).to_csv(out/'oof_predictions.csv',index=False);aggregate(rows,out)
    save(out/'run.json',dict(status='complete' if not notes else 'warnings_need_review',
        seconds=time.perf_counter()-start,warnings=sorted(set(notes)),source_run=source,
        code_sha256=digest(__file__),support='All models/H use identical receiver targets v>=60s',
        interpretation='Forecast error curve, not independent physical-delay identification'))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['smoke','evaluate','horizon'])
    parser.add_argument('--output');parser.add_argument('--horizons',nargs='+',type=float,default=[0,20])
    parser.add_argument('--source',default='causal_coarse_v1');a=parser.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        elif a.mode=='evaluate':evaluate(output_dir(a.output),a.horizons)
        else:horizon(output_dir(a.output),a.source)
