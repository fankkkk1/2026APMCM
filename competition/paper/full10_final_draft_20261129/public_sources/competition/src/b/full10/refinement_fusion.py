"""Fixed HGB multi-heat integration, explicit data and round budgets."""
import argparse
import time
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from refinement_common import HGB,load_heats,quality_mask,save,digest,output_dir,metrics
from refinement_featurebank import features


def equal_heat_weights(groups):
    labels,counts=np.unique(groups,return_counts=True)
    weights=np.empty(len(groups))
    for group,count in zip(labels,counts):weights[groups==group]=len(groups)/(len(labels)*count)
    totals=[weights[groups==group].sum() for group in labels]
    if not np.allclose(totals,len(groups)/len(labels),rtol=1e-12,atol=1e-10):raise AssertionError('heat weights')
    if not np.isclose(weights.sum(),len(groups),rtol=1e-12):raise AssertionError('weight normalization')
    return weights


def fit(x,y,test,rounds,weight=None):
    config={**HGB,'max_iter':rounds}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always');p=np.empty((len(test),2))
        for j in range(2):
            model=HistGradientBoostingRegressor(**config)
            model.fit(x,y[:,j],sample_weight=weight);p[:,j]=model.predict(test)
    if not np.isfinite(p).all():raise ValueError('Nonfinite prediction')
    return p,[str(w.message) for w in caught]


def smoke():
    g=np.array(['a']*3+['b']*9);w=equal_heat_weights(g)
    assert np.isclose(w[:3].sum(),6) and np.isclose(w[3:].sum(),6)
    experts=np.array([[[1.,2.],[3.,4.]],[[5.,6.],[7.,8.]]])
    assert np.array_equal(np.mean(experts,axis=0),np.array([[3.,4.],[5.,6.]]))
    print({'status':'PASS','equal_weight_total':float(w.sum()),'code_sha256':digest(__file__)},flush=True)


def evaluate(out):
    started=time.perf_counter();heats=load_heats()
    bank={h['heat']:features(h) for h in heats}
    for h in heats:bank[h['heat']]['oxygen']=h['oxygen_m3'][:,None]/1000
    g=np.concatenate([np.repeat(h['heat'],len(h['time_s'])) for h in heats])
    y=np.concatenate([h['gas'] for h in heats]);t=np.concatenate([h['time_s'] for h in heats])
    qm=np.concatenate([quality_mask(h['heat'],h['time_s']) for h in heats])
    predictions=[];scores=[];costs=[];notes=[]
    for budget in ['oxygen','process2','optical93','fusion93_process2']:
        x=np.concatenate([bank[h['heat']][budget] for h in heats])
        for held in np.unique(g):
            test=g==held;train=~test;training_heats=np.unique(g[train]);assert len(training_heats)==9
            for strategy in ['pooled_rows150','pooled_heats150','experts_mean150','experts_mean17']:
                wall=time.perf_counter();ws=[];rounds=17 if strategy=='experts_mean17' else 150
                if strategy.startswith('pooled'):
                    w=equal_heat_weights(g[train]) if strategy=='pooled_heats150' else None
                    p,ws=fit(x[train],y[train],x[test],rounds,w)
                    models=1;weight_sum=float(w.sum()) if w is not None else int(train.sum())
                else:
                    candidates=[]
                    for source in training_heats:
                        use=g==source;assert not np.any(use&test)
                        pp,ww=fit(x[use],y[use],x[test],rounds);candidates.append(pp);ws.extend(ww)
                    p=np.mean(np.stack(candidates),axis=0);models=len(candidates);weight_sum=int(train.sum())
                notes.extend(ws)
                costs.append(dict(heat=held,budget=budget,strategy=strategy,training_rows=int(train.sum()),
                    training_heats=list(training_heats),models_per_gas=models,rounds_per_model=rounds,
                    total_rounds_per_gas=rounds*models,weight_sum=weight_sum,seconds=time.perf_counter()-wall))
                for evaluation,mask in [('full',np.ones(test.sum(),dtype=bool)),('quality_masked',qm[test])]:
                    for metric in metrics(y[test][mask],p[mask],t[test][mask]):
                        scores.append(dict(heat=held,budget=budget,strategy=strategy,evaluation=evaluation,**metric))
                predictions.append(pd.DataFrame(dict(heat=held,budget=budget,strategy=strategy,target_time_s=t[test],
                    co2_true=y[test,0],co_true=y[test,1],co2_pred_raw=p[:,0],co_pred_raw=p[:,1],quality_keep=qm[test])))
        print('integration comparison complete',budget,flush=True)
    pd.DataFrame(scores).to_csv(out/'per_heat_metrics.csv',index=False)
    pd.concat(predictions,ignore_index=True).to_csv(out/'oof_predictions.csv',index=False)
    numeric=['mae','rmse','r2','absolute_relative_volume_error']
    pd.DataFrame(scores).groupby(['budget','strategy','evaluation','gas'],as_index=False)[numeric].mean().to_csv(out/'macro_metrics.csv',index=False)
    save(out/'costs.json',costs)
    save(out/'run.json',dict(status='complete' if not notes else 'warnings_need_review',warnings=sorted(set(notes)),
        seconds=time.perf_counter()-started,code_sha256=digest(__file__),HGB=HGB,scope='Fixed developmental comparison; round budgets are explicit, not identical compute'))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['smoke','evaluate']);parser.add_argument('--output');args=parser.parse_args()
    with threadpool_limits(limits=4):
        if args.mode=='smoke':smoke()
        else:evaluate(output_dir(args.output))
