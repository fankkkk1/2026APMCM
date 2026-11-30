"""Matched outer counter gaps with train-only inner smoothing selection.

All compared methods score exactly the same original cumulative-volume points.
No late-tail truncation, reset removal, or unknown true-flow accuracy is assumed.
"""
import argparse
import time
import numpy as np
import pandas as pd
from scipy.interpolate import make_smoothing_spline
from threadpoolctl import threadpool_limits
from feasibility import oxygen_spline
from refinement_common import load_heats,output_dir,save,digest


def safe_fit(h,keep,spacing,penalty):
    t,c=h['time_s'],h['oxygen_m3']
    # The solver's numerical scale is also constructed without hidden values.
    safe=np.interp(t,t[keep],c[keep])
    result=oxygen_spline(t,safe,spacing,penalty,keep=keep)
    if result['iterations']>=30:raise RuntimeError('IRLS iteration limit')
    if result['q'].min()<-1e-10 or np.any(np.diff(result['c'])<-1e-8):
        raise AssertionError('Positive flow/integral consistency violated')
    return result


def gap(n,fraction):
    center=round((n-1)*fraction);indices=np.arange(center-10,center+10)
    mask=np.zeros(n,dtype=bool);mask[indices]=True
    assert not mask[0] and not mask[-1]
    return mask


def compare(h):
    t,c=h['time_s'],h['oxygen_m3'];n=len(t);rows=[];trials=[]
    for fraction in [.2,.4,.6,.8]:
        hidden=gap(n,fraction);candidates=[]
        for spacing in [5.,10.,20.]:
            for penalty in [1e-5,.001,.1]:
                losses=[]
                for inner_fraction in [.32,.68]:
                    inner=gap(n,inner_fraction)&~hidden;keep=~(hidden|inner)
                    fit=safe_fit(h,keep,spacing,penalty)
                    losses.append(float(np.sqrt(np.mean((fit['c'][inner]-c[inner])**2))))
                candidate=dict(heat=h['heat'],outer_fraction=fraction,spacing_s=spacing,
                               penalty=penalty,inner_rmse_m3=float(np.mean(losses)))
                trials.append(candidate);candidates.append(candidate)
        minimum=min(x['inner_rmse_m3'] for x in candidates)
        near=[x for x in candidates if x['inner_rmse_m3']<=1.02*minimum]
        chosen=min(near,key=lambda x:(-x['spacing_s'],-x['penalty']))
        keep=~hidden;fit=safe_fit(h,keep,chosen['spacing_s'],chosen['penalty'])
        spline=make_smoothing_spline(t[keep],c[keep])
        predictions={'positive_integrated':fit['c'],'GCV_spline':spline(t),
                     'linear':np.interp(t,t[keep],c[keep])}
        for model,pred in predictions.items():
            q=fit['q'] if model=='positive_integrated' else (
                spline.derivative()(t) if model=='GCV_spline' else np.diff(pred)/.5)
            rows.append(dict(heat=h['heat'],outer_fraction=fraction,model=model,
                n_hidden=int(hidden.sum()),first_hidden_s=float(t[hidden][0]),last_hidden_s=float(t[hidden][-1]),
                rmse_m3=float(np.sqrt(np.mean((pred[hidden]-c[hidden])**2))),
                mae_m3=float(np.abs(pred[hidden]-c[hidden]).mean()),min_flow_m3_s=float(q.min()),
                negative_flow_fraction=float(np.mean(q<0)),
                chosen_spacing_s=chosen['spacing_s'] if model=='positive_integrated' else None,
                chosen_penalty=chosen['penalty'] if model=='positive_integrated' else None))
    return rows,trials


def smoke():
    h=next(x for x in load_heats() if x['heat']=='6C02059');hidden=gap(len(h['time_s']),.4)
    keep=~hidden;a=safe_fit(h,keep,10,.001)
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    changed['oxygen_m3'][hidden]+=10000;b=safe_fit(changed,keep,10,.001)
    err=float(np.max(np.abs(a['c']-b['c'])))
    assert err==0
    f=a['function'];primitive=a['primitive'];t=h['time_s'];mid=(t[:-1]+t[1:])/2
    numerical=(primitive(t[1:])-primitive(t[:-1]))
    assert np.isfinite(numerical).all() and f(mid).min()>=0
    print(dict(status='PASS',hidden_counter_mutation_max_error=err,
        flow_min=float(a['q'].min()),solver_status=a['status'],irls_iterations=a['iterations'],
        code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    started=time.perf_counter();rows=[];trials=[]
    for h in load_heats():
        r,c=compare(h);rows.extend(r);trials.extend(c)
        pd.DataFrame(rows).to_csv(out/'outer_block_metrics.csv',index=False)
        pd.DataFrame(trials).to_csv(out/'inner_selection.csv',index=False)
        print('counter matched gaps complete',h['heat'],flush=True)
    table=pd.DataFrame(rows)
    perheat=table.groupby(['heat','model'],as_index=False)[['rmse_m3','mae_m3','negative_flow_fraction']].mean()
    perheat.to_csv(out/'per_heat_metrics.csv',index=False)
    macro=perheat.groupby('model',as_index=False)[['rmse_m3','mae_m3','negative_flow_fraction']].mean()
    macro.to_csv(out/'macro_metrics.csv',index=False)
    save(out/'run.json',dict(status='complete',seconds=time.perf_counter()-started,
        code_sha256=digest(__file__),outer_gaps=40,inner_candidates_per_outer=9,
        inner_gaps_per_candidate=2,scope='Nested matched cumulative-counter interpolation, not true-flow accuracy'))
    print(macro.to_string(index=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','evaluate']);p.add_argument('--output');a=p.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        else:evaluate(output_dir(a.output))
