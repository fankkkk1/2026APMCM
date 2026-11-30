"""Blind cumulative-oxygen-only baselines; no blind targets are read by fits."""
import argparse
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from refinement_common import load_heats,quality_mask,output_dir,save,digest
from refinement_fusion import fit,equal_heat_weights


def predict(heats):
    blind=next(h for h in heats if h['heat']=='6B03205')
    historical=[h for h in heats if h['heat']!='6B03205']
    assert len(historical)==9
    x=np.concatenate([h['oxygen_m3'][:,None]/1000 for h in historical])
    y=np.concatenate([h['gas'] for h in historical])
    g=np.concatenate([np.repeat(h['heat'],len(h['time_s'])) for h in historical])
    qm=np.concatenate([quality_mask(h['heat'],h['time_s']) for h in historical])
    test=blind['oxygen_m3'][:,None]/1000;t=blind['time_s'];rows=[];summaries=[];notes=[]
    for policy,keep in [('full',np.ones(len(x),dtype=bool)),('quality_masked',qm)]:
        for weighting in ['rows','heats']:
            w=equal_heat_weights(g[keep]) if weighting=='heats' else None
            raw,ws=fit(x[keep],y[keep],test,150,w);notes.extend(ws);p=np.maximum(raw,0)
            cumulative=np.vstack([np.zeros(2),np.cumsum(np.diff(t)[:,None]*(p[1:]+p[:-1])/2,axis=0)])
            rows.append(pd.DataFrame(dict(heat=blind['heat'],budget='oxygen',training_policy=policy,weighting=weighting,
                origin_time_s=t,target_time_s=t,horizon_s=0,co2_pred_raw=raw[:,0],co_pred_raw=raw[:,1],
                co2_pred=p[:,0],co_pred=p[:,1],G_co2_m3=cumulative[:,0],G_co_m3=cumulative[:,1])))
            summaries.append(dict(budget='oxygen',training_policy=policy,weighting=weighting,training_rows=int(keep.sum()),
                training_heats=sorted(set(g[keep])),weight_sum=float(w.sum()) if w is not None else int(keep.sum()),
                co2_window_pred_volume_m3=float(cumulative[-1,0]),co_window_pred_volume_m3=float(cumulative[-1,1])))
    return pd.concat(rows,ignore_index=True),summaries,notes


def smoke():
    heats=load_heats();a,summary,ws=predict(heats)
    for h in heats:
        if h['heat']=='6B03205':h['gas']+=100000
    b,_,ww=predict(heats)
    assert not ws and not ww and np.array_equal(a[['co2_pred_raw','co_pred_raw']],b[['co2_pred_raw','co_pred_raw']])
    assert len(a)==4*1479
    print(dict(status='PASS',blind_label_mutation_error=0,prediction_rows=len(a),code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    start=time.perf_counter();data,summary,notes=predict(load_heats())
    data.to_csv(out/'heat_6B03205_oxygen_baselines.csv',index=False)
    pd.DataFrame(summary).to_csv(out/'prediction_summary.csv',index=False)
    save(out/'run.json',dict(status='complete' if not notes else 'warnings_need_review',warnings=notes,
        seconds=time.perf_counter()-start,code_sha256=digest(__file__),blind_labels_used=False,scope='Four fixed oxygen-only blind baselines, no accuracy claim'))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['smoke','evaluate']);parser.add_argument('--output');args=parser.parse_args()
    with threadpool_limits(limits=4):
        if args.mode=='smoke':smoke()
        else:evaluate(output_dir(args.output))
