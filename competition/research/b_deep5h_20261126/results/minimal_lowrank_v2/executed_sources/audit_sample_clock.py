"""Describe observed holds and cross-channel change times, not sensor firmware.

Unchanged observations do not reveal whether an instrument published a new equal
value. This is an audit of recorded change times only; it does not infer true
acquisition timestamps, independent replicate counts, or a physical delay.
"""
import argparse
import time
import numpy as np
import pandas as pd
from common import ROOT,STAGE,load_heats,begin,save,digest


def runs(x):
    x=np.asarray(x)
    changed=np.r_[True,np.any(np.diff(x,axis=0)!=0,axis=1)] if x.ndim==2 else np.r_[True,np.diff(x)!=0]
    starts=np.flatnonzero(changed);ends=np.r_[starts[1:],len(x)]
    return starts,ends


def audit(out):
    started=time.perf_counter();rows=[];hist=[];holds=[];inputs=[]
    for h in load_heats():
        t,c,y=h["time_s"],h["oxygen_m3"],h["gas"]
        inputs.append(dict(path=h["path"],sha256=h["sha256"]))
        events={}
        for name,x in [("oxygen",c),("CO2",y[:,0]),("CO",y[:,1]),("gas_pair",y)]:
            a,b=runs(x);dur=b-a
            for length,count in zip(*np.unique(dur,return_counts=True)):
                hist.append(dict(heat=h["heat"],channel=name,hold_frames=int(length),runs=int(count)))
            for start,end in zip(a,b):
                holds.append(dict(heat=h["heat"],channel=name,start_index=int(start),end_index_exclusive=int(end),
                    start_time_s=t[start],frames=int(end-start)))
            event=np.zeros(len(t),bool);event[a]=True;event[0]=False;events[name]=event
            rows.append(dict(heat=h["heat"],channel=name,rows=len(t),recorded_changes=int(event.sum()),
                equal_adjacent_fraction=float(1-event[1:].mean()),median_hold_frames=float(np.median(dur)),
                max_hold_frames=int(dur.max()),hold2_fraction_among_runs=float((dur==2).mean())))
        for gas in ["CO2","CO","gas_pair"]:
            oxygen=events["oxygen"];gaschange=events[gas]
            union=oxygen|gaschange
            near=np.r_[False,oxygen[:-1]]|oxygen|np.r_[oxygen[1:],False]
            rows.append(dict(heat=h["heat"],channel="coincidence_"+gas,rows=len(t),
                recorded_changes=int(gaschange.sum()),
                same_frame_fraction=float((oxygen&gaschange).sum()/gaschange.sum()) if gaschange.any() else None,
                within_half_second_fraction=float((near&gaschange).sum()/gaschange.sum()) if gaschange.any() else None,
                change_indicator_jaccard=float((oxygen&gaschange).sum()/union.sum()) if union.any() else None))
    pd.DataFrame(rows).to_csv(out/"recorded_change_audit.csv",index=False)
    pd.DataFrame(hist).to_csv(out/"hold_histogram.csv",index=False)
    pd.DataFrame(holds).to_csv(out/"hold_runs.csv",index=False)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-started,inputs=inputs,
        source_sha256=digest(__file__),sample_step_s=.5,
        limits=["Observed equal values can be new equal readings or stale held readings",
                "Dense-row time weighting is not a claim of independent experimental units",
                "A run of L identical targets contributes L times its per-row loss when predictors also match; predictors generally vary within a target run",
                "No conclusion about actual clock synchronization or physical transport delay follows from change coincidence alone"]))
    print(dict(status="complete",heats=10,run_rows=len(holds)),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);a=p.parse_args()
    out=begin(a.output,dict(scope="Observed sample-hold and change-time description only"));audit(out)
