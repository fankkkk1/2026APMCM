"""Fixed saturation-fill trajectory at 20/100/300 iterations, no new model."""
import argparse
import time
import numpy as np
import pandas as pd
from sklearn.utils.extmath import randomized_svd
from threadpoolctl import threadpool_limits
from refinement_common import SEED,load_heats,save,digest,output_dir
from refinement_spectra import full_censored


def trajectory(raw,cap,budgets=(20,100,300)):
    obs=np.minimum(np.asarray(raw,dtype=float),cap);sat=obs>=cap;valid=~sat
    if np.any(~valid.any(axis=0)):raise ValueError('unidentified_full_saturation_column')
    if not sat.any():raise ValueError('This diagnostic requires censored points')
    y=np.log1p(obs)
    b=np.array([np.median(row[ok]) if ok.any() else np.log1p(cap) for row,ok in zip(y,valid)])
    mu=np.nanmedian(np.where(valid,y-b[:,None],np.nan),axis=0)
    residual=y-b[:,None]-mu;filled=residual.copy();rows=[];trace=[];snapshots={};converged=False
    for iteration in range(1,max(budgets)+1):
        u,s,vt=randomized_svd(filled,n_components=8,n_oversamples=10,n_iter=3,random_state=SEED)
        A=u*s;rank=A@vt;new=np.maximum(rank[sat],residual[sat])
        change=float(np.linalg.norm(new-filled[sat])/max(np.linalg.norm(filled[sat]),1.))
        filled[sat]=new;converged=change<1e-5
        if iteration in budgets or iteration%10==0 or converged:
            pred=np.maximum(np.expm1(b[:,None]+mu+rank),0);pred[sat]=np.maximum(pred[sat],cap)
            if not np.isfinite(pred).all():raise ValueError('Nonfinite saturation inference')
            trace.append(dict(iterations=iteration,relative_fill_change=change,maximum_prediction=float(pred.max()),converged=converged))
        if iteration in budgets or converged:
            for budget in budgets:
                if (budget==iteration or (converged and budget>=iteration)) and budget not in snapshots:
                    error=pred[sat]-raw[sat];den=np.linalg.norm(raw[sat])
                    rows.append(dict(budget=budget,iterations=iteration,converged=converged,relative_fill_change=change,
                        saturated_points=int(sat.sum()),maximum_prediction=float(pred.max()),max_to_cap=float(pred.max()/cap),
                        final_bound_violations=int(np.sum(pred[sat]<cap)),clipped_only_relative_l2=float(np.linalg.norm(error)/den),
                        uncensored_relative_l2=float(np.linalg.norm(pred[valid]-raw[valid])/np.linalg.norm(raw[valid]))))
                    snapshots[budget]=pred.copy()
        if converged:break
    assert set(snapshots)==set(budgets)
    return rows,trace,snapshots


def smoke():
    # A small positive rank-one fixture with several capped cells.
    raw=np.outer(np.linspace(2,10,18),np.linspace(1,3,20));cap=20.
    rows,trace,snaps=trajectory(raw,cap,budgets=(20,))
    reference,_=full_censored(raw,cap)
    assert np.array_equal(snaps[20],reference)
    assert rows[0]['final_bound_violations']==0
    print(dict(status='PASS',twenty_iteration_prediction_difference=0,code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    start=time.perf_counter();heats=load_heats();rows=[];traces=[]
    for h in heats:
        if h['attachment'] not in [1,3,5,6]:continue
        raw=h['intensity'];cases=[('natural',65535.)] if h['attachment'] in [5,6] else [(f'artificial_{fraction}',fraction*raw.max()) for fraction in [.35,.5]]
        for label,cap in cases:
            scores,trace,snapshots=trajectory(raw,cap)
            reference,_=full_censored(raw,cap)
            delta=float(np.max(np.abs(snapshots[20]-reference)))
            if delta!=0:raise AssertionError('20-iteration baseline drift')
            for score in scores:
                if label=='natural':score['clipped_only_relative_l2']=None
                rows.append(dict(heat=h['heat'],case=label,cap=float(cap),baseline20_max_abs_difference=delta,**score))
            traces.extend(dict(heat=h['heat'],case=label,cap=float(cap),**r) for r in trace)
            pd.DataFrame(rows).to_csv(out/'budget_metrics.csv',index=False)
            pd.DataFrame(traces).to_csv(out/'iteration_trace.csv',index=False)
            print('saturation budget complete',h['heat'],label,flush=True)
    save(out/'run.json',dict(status='complete',code_sha256=digest(__file__),seconds=time.perf_counter()-start,
        budgets=[20,100,300],rank=8,tolerance=1e-5,scope='Six fixed numeric sensitivity cases, no natural-cap truth or block-score replacement'))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['smoke','evaluate']);parser.add_argument('--output');args=parser.parse_args()
    with threadpool_limits(limits=4):
        if args.mode=='smoke':smoke()
        else:evaluate(output_dir(args.output))
