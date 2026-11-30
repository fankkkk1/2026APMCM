"""Narrow integration experiment: complete H0, source-only 5/6 selection.

No old study writer/cache is called. All outputs stay in this integration folder.
Run with the project interpreter and -B from the project root.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import platform
import sys
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from common import ROOT, STAGE, digest, save

DEEP=ROOT/'competition/research/b_deep5h_20261126'
spec=importlib.util.spec_from_file_location('integrated_deep_readonly',DEEP/'src/common.py')
legacy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
from refinement_common import HGB, quality_mask
from refinement_featurebank import features

CANDIDATES=('C_brightness5','fusion_brightness6')
FIXED=('oxygen','contrasts6',*CANDIDATES)


def read_data(minimal=False):
    heats=legacy.load_heats()
    if minimal:
        chosen={'6B03205','6B03206','6C02057','6C02059'}
        heats=[truncate(h,h['time_s']<=180.) for h in heats if h['heat'] in chosen]
    pieces={k:[] for k in ['x93','proc16','C','y','t','g','keep','attachment']}
    for h in heats:
        b=features(h);n=len(h['time_s'])
        for k,v in dict(x93=b['optical93'],proc16=b['fusion93_process16'][:,93:],
            C=h['oxygen_m3'],y=h['gas'],t=h['time_s'],g=np.repeat(h['heat'],n),
            keep=quality_mask(h['heat'],h['time_s']),attachment=np.repeat(h['attachment'],n)).items():
            pieces[k].append(v)
    d={k:np.concatenate(v) for k,v in pieces.items()}
    assert d['x93'].shape==(len(d['t']),93)
    assert all(np.isfinite(d[k]).all() for k in ['x93','proc16','C','y','t'])
    assert not pd.DataFrame({'heat':d['g'],'time':d['t']}).duplicated().any()
    if not minimal:assert len(d['t'])==13589 and d['keep'].sum()==13446
    return d,heats


def truncate(h,mask):
    n=len(h['time_s'])
    return {k:v[mask].copy() if isinstance(v,np.ndarray) and v.ndim and len(v)==n else v
            for k,v in h.items()}


def matrices(d):
    c=(d['C'][:,None]/1000).astype(np.float32);b=d['x93'][:,88:92]
    x=dict(oxygen=c,contrasts6=d['x93'][:,82:88],
        C_brightness5=np.column_stack([c,b]),
        fusion_brightness6=np.column_stack([b,d['proc16'][:,[1,3]]]))
    for name,dimension in zip(FIXED,[1,6,5,6]):
        assert x[name].shape==(len(c),dimension) and x[name].dtype==np.float32
    assert np.array_equal(c[:,0],d['proc16'][:,1])
    return x


def fit(x,y,xt,config):
    return legacy.fit_hgb(x,y,xt,config=config)


def macro_rmse(y,p,g):
    p=np.maximum(p,0.)
    assert y.shape==p.shape and np.isfinite(p).all()
    return np.mean([np.sqrt(np.mean((y[g==h]-p[g==h])**2,axis=0)) for h in np.unique(g)],axis=0)


def ratios(loss,base):
    return [float(a/b) if b>0 else (0. if a==0 else float('inf')) for a,b in zip(loss,base)]


def select(d,x,train,config):
    ix=np.flatnonzero(train);g=d['g'][ix]
    if len(np.unique(g))<3:raise ValueError('Three source groups required')
    oof={k:np.full((len(ix),2),np.nan) for k in ['oxygen',*CANDIDATES]}
    ledger=[]
    for tr,va in GroupKFold(3).split(ix,groups=g):
        a,v=ix[tr],ix[va];A=list(np.unique(d['g'][a]));V=list(np.unique(d['g'][v]))
        assert not set(A)&set(V)
        for name in oof:oof[name][va]=fit(x[name][a],d['y'][a],x[name][v],config)
        ledger.append(dict(training_heats=A,validation_heats=V,training_rows=len(a),validation_rows=len(v)))
    losses={k:macro_rmse(d['y'][ix],p,g) for k,p in oof.items()}
    trials=[]
    for name in CANDIDATES:
        rel=ratios(losses[name],losses['oxygen'])
        trials.append(dict(model=name,rmse_CO2_CO=losses[name].tolist(),relative_CO2_CO=rel,
                           J=float(np.mean(rel)),dimension=x[name].shape[1]))
    best=min(r['J'] for r in trials)
    near=[r for r in trials if r['J']<=best+1e-12]
    chosen=min(near,key=lambda r:(r['dimension'],r['model']))['model']
    record=dict(selected=chosen,source_heats=list(np.unique(g)),source_rows=len(ix),trials=trials,
                baseline_rmse_CO2_CO=losses['oxygen'].tolist(),inner_folds=ledger,
                sample_weight=None,clipped_loss=True)
    return chosen,record


def outer_fold(d,x,held,config):
    test=d['g']==held;train=~test
    choice,record=select(d,x,train,config)
    assert held not in record['source_heats']
    p={name:fit(x[name][train],d['y'][train],x[name][test],config) for name in FIXED}
    p['selected_fusion']=p[choice].copy()
    return p,dict(held=held,**record)


def append(frames,d,ix,p,protocol,name):
    legacy.append_predictions(frames,d,ix,p,study='integrated_lowdim',protocol=protocol,
                              model=name,horizon_s=0)


def minimal(out):
    start=time.perf_counter();d,heats=read_data(True);x=matrices(d);config={'max_iter':20}
    frames=[];choices=[];predictions={}
    for held in np.unique(d['g']):
        p,r=outer_fold(d,x,held,config);choices.append(r);predictions[held]=p
        ix=np.flatnonzero(d['g']==held)
        for name,v in p.items():append(frames,d,ix,v,'minimal_180s',name)
    held=np.unique(d['g'])[0];test=d['g']==held;mut={**d,'y':d['y'].copy()}
    mut['y'][test]+=1000.
    altered,changed_choice=outer_fold(mut,x,held,config)
    label_error=max(float(np.max(abs(altered[n]-predictions[held][n]))) for n in altered)
    assert label_error==0 and changed_choice==choices[0]
    independent=HistGradientBoostingRegressor(**{**HGB,**config})
    independent.fit(x['C_brightness5'][~test],d['y'][~test,0],sample_weight=None)
    single_error=float(np.max(abs(independent.predict(x['C_brightness5'][test])-predictions[held]['C_brightness5'][:,0])))
    assert single_error==0
    causal=[]
    for h in heats:
        cut=100;prefix=truncate(h,np.arange(len(h['time_s']))<=cut)
        changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
        changed['intensity']=changed['intensity'].astype(float)
        changed['intensity'][cut+1:]+=100000
        changed['oxygen_m3'][cut+1:]+=10000
        a,b,c=features(h),features(prefix),features(changed)
        for key in a:
            assert np.array_equal(a[key][:cut+1],b[key])
            assert np.array_equal(a[key][:cut+1],c[key][:cut+1])
        causal.append(dict(heat=h['heat'],last_prefix_s=float(h['time_s'][cut]),maximum_difference=0.))
    macro=legacy.export_predictions(out,frames)
    save(out/'choices.json',choices)
    save(out/'checks.json',dict(status='PASS_AUTHOR_MINIMAL',seconds=time.perf_counter()-start,
        rows=len(d['t']),heats=len(heats),max_iter=20,label_mutation_max_difference=label_error,
        independent_single_gas_max_difference=single_error,causal_prefix=causal,
        columns={'C_brightness5':['C/1000','bEMA4','bEMA20','bEMA60','bEMA20_running_drop'],
                 'fusion_brightness6':['bEMA4','bEMA20','bEMA60','bEMA20_running_drop','C/1000','q10/10']},
        source_sha256=digest(__file__)))
    print(macro.to_string(index=False),flush=True)


def replay(out):
    ours=pd.read_csv(out/'predictions.csv');wanted=['oxygen','contrasts6','fusion_brightness6']
    parts=[];path=DEEP/'results/ablation_v1/predictions.csv'
    for chunk in pd.read_csv(path,chunksize=100000):
        take=(chunk.protocol=='full_H0')&chunk.model.isin(wanted)
        if take.any():parts.append(chunk.loc[take])
    old=pd.concat(parts,ignore_index=True);new=ours[(ours.protocol=='full_H0')&ours.model.isin(wanted)]
    keys=['model','heat','gas','target_time_s']
    joined=new.merge(old,on=keys,suffixes=('_new','_old'),validate='one_to_one',how='outer',indicator=True)
    assert joined['_merge'].eq('both').all() and len(joined)==13589*2*3
    errors={c:float(np.max(abs(joined[c+'_new']-joined[c+'_old']))) for c in ['truth','prediction_raw','prediction']}
    assert max(errors.values())<=1e-10
    save(out/'replay.json',dict(status='PASS',compared_rows=len(joined),maximum_differences=errors,
        old_predictions=str(path.relative_to(ROOT)),old_sha256=digest(path)))


def full(out):
    start=time.perf_counter();d,heats=read_data();x=matrices(d);frames=[];choices=[]
    for held in np.unique(d['g']):
        p,r=outer_fold(d,x,held,{});choices.append(dict(protocol='full_H0',**r))
        ix=np.flatnonzero(d['g']==held)
        for name,v in p.items():append(frames,d,ix,v,'full_H0',name)
        print(dict(event='outer',held=held,selected=r['selected'],seconds=time.perf_counter()-start),flush=True)
    for source,target in [('6B','6C'),('6C','6B')]:
        train=np.char.startswith(d['g'],source)&(d['t']>=60)
        test=np.char.startswith(d['g'],target)&(d['t']>=60)
        name,r=select(d,x,train,{})
        assert not set(r['source_heats'])&set(d['g'][test])
        choices.append(dict(protocol=source+'_to_'+target,target_heats=list(np.unique(d['g'][test])),**r))
        for key in ['oxygen','contrasts6',*CANDIDATES]:
            p=fit(x[key][train],d['y'][train],x[key][test],{})
            append(frames,d,np.flatnonzero(test),p,source+'_to_'+target,key)
            if key==name:append(frames,d,np.flatnonzero(test),p.copy(),source+'_to_'+target,'selected_fusion')
        print(dict(event='domain',source=source,selected=name,seconds=time.perf_counter()-start),flush=True)
    all_rows=np.ones(len(d['t']),bool);chosen,record=select(d,x,all_rows,{})
    choices.append(dict(protocol='all_ten_for_new_heat',**record))
    models={}
    for name in ['oxygen','contrasts6',chosen]:
        models[name]=[]
        for j in range(2):
            m=HistGradientBoostingRegressor(**HGB);m.fit(x[name],d['y'][:,j],sample_weight=None)
            models[name].append(m)
    bundle=dict(schema_version=1,selected_fusion=chosen,models=models,H_s=0,
        gas_order=['CO2','CO'],units='m3/s as stated in the problem',parameters=HGB,
        feature_source_sha256=digest(ROOT/'competition/src/b/full10/refinement_featurebank.py'),
        selection=record,validation_scope='Ten-heat development; new-heat performance unknown')
    joblib.dump(bundle,out/'new_heat_models.joblib')
    reloaded=joblib.load(out/'new_heat_models.joblib')
    for name,ms in models.items():
        for j,m in enumerate(ms):
            assert np.array_equal(m.predict(x[name][:30]),reloaded['models'][name][j].predict(x[name][:30]))
    macro=legacy.export_predictions(out,frames);save(out/'choices.json',choices);replay(out)
    save(out/'run.json',dict(status='complete',seconds=time.perf_counter()-start,
        rows=len(d['t']),heats=len(heats),chosen_for_new_heat=chosen,config=HGB,
        source_sha256=digest(__file__),feature_source_sha256=bundle['feature_source_sha256'],
        inputs=[dict(path=h['path'],sha256=h['sha256']) for h in heats],
        versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__),
        final_model_roundtrip='exact',scope='Developmental, not new blind evaluation'))
    print(macro[macro.evaluation=='full'].to_string(index=False),flush=True)


def predict_heat(h,bundle):
    """Predict H=0 from this heat's available causal prefix; no gas labels used."""
    b=features(h);d=dict(C=h['oxygen_m3'],x93=b['optical93'],proc16=b['fusion93_process16'][:,93:])
    x=matrices(d)
    return {name:np.maximum(np.column_stack([m.predict(x[name]) for m in ms]),0.)
            for name,ms in bundle['models'].items()}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['minimal','full']);p.add_argument('--output',required=True)
    a=p.parse_args()
    if not a.output.replace('_','').isalnum():raise ValueError('Use a simple new output identifier')
    out=STAGE/'results'/a.output;out.mkdir(exist_ok=False)
    (out/'executed_integrated_q3.py').write_bytes(Path(__file__).read_bytes())
    with threadpool_limits(limits=4):
        {'minimal':minimal,'full':full}[a.mode](out)
