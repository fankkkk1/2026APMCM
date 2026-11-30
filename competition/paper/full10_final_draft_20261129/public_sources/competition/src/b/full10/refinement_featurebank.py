"""Reviewed 93-dimensional causal feature bank under our fixed model budget.

Method provenance: user-supplied q3_causal.py transcript and local read-only
source; independently implemented here with no tail cuts or external execution.
"""
import argparse
import time
from pathlib import Path
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from refinement_common import (DT,load_heats,ema,process_state,quality_mask,
                               output_dir,save,digest,metrics)
from refinement_prediction import fit_predict,add_result,aggregate


def causal_median(x,width=5):
    pad=np.concatenate([np.repeat(x[:1],width-1,axis=0),x],axis=0)
    return np.median(np.stack([pad[j:j+len(x)] for j in range(width)]),axis=0)


def external93(h):
    s=h['intensity'];w=h['wavelength_nm'];edges=np.arange(350.,1007.,16.)
    index=np.digitize(w,edges)-1
    boxes=causal_median(np.column_stack([s[:,index==b].mean(axis=1) for b in range(len(edges)-1)]))
    brightness=np.log(np.maximum(boxes.mean(axis=1),1.))
    shape=np.log(np.maximum(boxes,1.))-brightness[:,None]
    bands=[(763,772),(586,592),(900,1000),(780,800),(600,620),(450,550)]
    local=causal_median(np.column_stack([s[:,(w>=a)&(w<=b)].mean(axis=1) for a,b in bands]))
    local=np.log(np.maximum(local,1.))
    contrasts=np.column_stack([local[:,0]-local[:,3],local[:,1]-local[:,4],local[:,2]-local[:,5]])
    b20=ema(brightness,20.);sat=np.mean(s==65535,axis=1)*s.shape[1]
    x=np.column_stack([ema(shape,4.),ema(shape,20.),ema(contrasts,4.),ema(contrasts,20.),
        ema(brightness,4.),b20,ema(brightness,60.),b20-np.maximum.accumulate(b20),ema(sat,4.)])
    if x.shape!=(len(s),93) or not np.isfinite(x).all():raise AssertionError('93 feature contract')
    return x.astype(np.float32)


def features(h):
    optical=external93(h);proc=process_state(h)
    # process_state columns at lag zero: time, C, 4s slope, 10s slope.
    p2=proc[:,[1,3]]
    return {'optical93':optical,'fusion93_process16':np.column_stack([optical,proc]),
            'fusion93_process2':np.column_stack([optical,p2]),'process2':p2}


def smoke():
    h=next(h for h in load_heats() if h['heat']=='6C02059');cut=200
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    changed['intensity'][cut+1:]+=100000;changed['oxygen_m3'][cut+1:]+=10000
    prefix={k:v[:cut+1].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==len(h['time_s']) else v
            for k,v in h.items()}
    a,b,c=features(h),features(changed),features(prefix)
    for key in a:
        assert np.array_equal(a[key][:cut+1],b[key][:cut+1])
        assert np.array_equal(a[key][:cut+1],c[key])
    print(dict(status='PASS',dimensions={k:v.shape[1] for k,v in a.items()},
        all_future_and_prefix_errors=0,code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    start=time.perf_counter();heats=load_heats()
    bank={h['heat']:features(h) for h in heats};rows=[];predictions=[];notes=[]
    y=np.concatenate([h['gas'] for h in heats]);g=np.concatenate([np.repeat(h['heat'],len(h['time_s'])) for h in heats])
    t=np.concatenate([h['time_s'] for h in heats]);qm=np.concatenate([quality_mask(h['heat'],h['time_s']) for h in heats])
    for budget in next(iter(bank.values())):
        config='process2_C_q10' if budget=='process2' else 'median5_ema4_20_60_fixed93_'+budget
        x=np.concatenate([bank[h['heat']][budget] for h in heats])
        for held in np.unique(g):
            test=g==held;train=~test
            p,ws=fit_predict('HGB',x[train],y[train],x[test]);notes.extend(ws)
            add_result(rows,predictions,'fixed_featurebank93','HGB',budget,0,held,None,None,
                y[test],p,t[test],t[test],qm[test],'full')
            for row in rows[-4:]:row['feature_configuration']=config
            predictions[-1]['feature_configuration']=config
            if budget in ['process2','fusion93_process2']:
                p,ws=fit_predict('HGB',x[train&qm],y[train&qm],x[test]);notes.extend(ws)
                add_result(rows,predictions,'fixed_featurebank93_masked_training','HGB',budget,0,held,None,None,
                    y[test],p,t[test],t[test],qm[test],'quality_masked')
                for row in rows[-4:]:row['feature_configuration']=config
                predictions[-1]['feature_configuration']=config
        print('feature bank complete',budget,flush=True)
    pd.DataFrame(rows).to_csv(out/'per_heat_metrics.csv',index=False)
    pd.concat(predictions,ignore_index=True).to_csv(out/'oof_predictions.csv',index=False);aggregate(rows,out)
    save(out/'run.json',dict(status='complete' if not notes else 'warnings_need_review',
        seconds=time.perf_counter()-start,warnings=sorted(set(notes)),code_sha256=digest(__file__),
        H=0,scope='Fixed equal-budget causal-feature comparison; not exact external model reproduction or final test'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','evaluate']);p.add_argument('--output');a=p.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        else:evaluate(output_dir(a.output))
