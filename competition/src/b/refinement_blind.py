"""Fixed-bank blind receiver-nowcast candidates and marginal coverage scores."""
import argparse
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from refinement_common import load_heats,quality_mask,output_dir,save,digest
from refinement_featurebank import features
from refinement_prediction import fit_predict


def marginal_share(training,test):
    lo,hi=np.percentile(training,[.5,99.5],axis=0)
    return np.mean((test<lo)|(test>hi),axis=1)


def fit_blind(heats,bank,budget,policy):
    train=[h for h in heats if h['heat']!='6B03205'];blind=next(h for h in heats if h['heat']=='6B03205')
    xs=[];ys=[]
    for h in train:
        keep=quality_mask(h['heat'],h['time_s']) if policy=='quality_masked' else np.ones(len(h['time_s']),dtype=bool)
        xs.append(bank[h['heat']][budget][keep]);ys.append(h['gas'][keep])
    x,y=np.concatenate(xs),np.concatenate(ys)
    p,notes=fit_predict('HGB',x,y,bank['6B03205'][budget])
    return p,notes,len(y)


def smoke():
    heats=load_heats();bank={h['heat']:features(h) for h in heats}
    p,notes,n=fit_blind(heats,bank,'process2','full');assert not notes
    changed=[]
    for h in heats:
        z=dict(h)
        if h['heat']=='6B03205':z['gas']=h['gas']+100000
        changed.append(z)
    q,notes,n2=fit_blind(changed,bank,'process2','full');assert not notes
    assert n==n2==12110 and np.array_equal(p,q)
    s=marginal_share(np.array([[0.,0.],[1.,1.],[2.,2.]]),np.array([[1.,3.]]))
    assert s[0]==.5
    print(dict(status='PASS',blind_target_mutation_prediction_error=0.,training_rows=n,
               constructed_marginal_share=s[0],code_sha256=digest(__file__)),flush=True)


def cumulative(y):
    return np.r_[0.,np.cumsum((y[1:]+y[:-1])*.25)]


def evaluate(out):
    start=time.perf_counter();heats=load_heats();bank={h['heat']:features(h) for h in heats}
    labeled=[h for h in heats if h['heat']!='6B03205'];blind=next(h for h in heats if h['heat']=='6B03205')
    references=[]
    for h in heats:
        train=[a for a in labeled if a['heat']!=h['heat']]
        all_x=np.concatenate([bank[a['heat']]['optical93'] for a in train])
        early=np.concatenate([bank[a['heat']]['optical93'][a['time_s']<60] for a in train])
        test=bank[h['heat']]['optical93'];sg=marginal_share(all_x,test);se=marginal_share(early,test)
        references.append(dict(heat=h['heat'],reference_heats=len(train),
            global_early_median=float(np.median(sg[h['time_s']<60])),
            global_late_median=float(np.median(sg[h['time_s']>=60])),
            phase_early_median=float(np.median(se[h['time_s']<60]))))
        if h['heat']=='6B03205':global_blind,phase_blind=sg,se
    pd.DataFrame(references).to_csv(out/'marginal_coverage_by_heat.csv',index=False)
    predictions=[];summary=[];notes=[];t=blind['time_s']
    for policy in ['full','quality_masked']:
        for budget in ['optical93','process2','fusion93_process2']:
            raw,ws,n=fit_blind(heats,bank,budget,policy);notes.extend(ws);p=np.maximum(raw,0)
            G=np.column_stack([cumulative(p[:,j]) for j in range(2)])
            predictions.append(pd.DataFrame(dict(heat='6B03205',input_budget=budget,training_policy=policy,
                origin_time_s=t,target_time_s=t,horizon_s=0,co2_pred_raw=raw[:,0],co_pred_raw=raw[:,1],
                co2_pred=p[:,0],co_pred=p[:,1],G_co2_m3=G[:,0],G_co_m3=G[:,1],
                optical_global_marginal_outside_share=global_blind,
                optical_early_reference_outside_share=phase_blind)))
            summary.append(dict(budget=budget,training_policy=policy,training_rows=n,
                co2_window_pred_volume_m3=float(G[-1,0]),co_window_pred_volume_m3=float(G[-1,1]),
                co2_first60_max=float(p[t<60,0].max()),co_first60_max=float(p[t<60,1].max())))
    pd.concat(predictions,ignore_index=True).to_csv(out/'heat_6B03205_candidates.csv',index=False)
    pd.DataFrame(summary).to_csv(out/'prediction_summary.csv',index=False)
    save(out/'run.json',dict(status='complete' if not notes else 'warnings_need_review',
        seconds=time.perf_counter()-start,warnings=sorted(set(notes)),code_sha256=digest(__file__),
        training_heat_ids=[h['heat'] for h in labeled],blind_labels_used=False,
        feature_configuration='median5_ema4_20_60_fixed93',horizon_s=0,
        scope='Blind candidate receiver curves and marginal coverage only; no true accuracy or source emission claim'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','evaluate']);p.add_argument('--output');a=p.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        else:evaluate(output_dir(a.output))
