"""Small implementation gate before any optional 686/688 full clock fit."""
import argparse
import time
import numpy as np
from threadpoolctl import threadpool_limits
from common import STAGE,load_heats,begin,save,digest
from clock_hgb import (ClockData,source_time,optical_state,sample_available_state,
                       generalized_inverse)


def main(output):
    start=time.perf_counter();out=begin(output,dict(scope="Four real prefixes, three clocks, small HGB"))
    t=np.arange(0,200.5,.5);h=dict(time_s=t,oxygen_m3=2+5*t)
    u=source_time(h,10,100);valid=np.isfinite(u)
    assert np.max(abs(u[valid]-(t[valid]-30)))<1e-10
    pt=np.array([0,.5,1,1.5,2]);pc=np.array([0,1,1,2,3.])
    assert np.allclose(generalized_inverse(pt,pc,np.array([.5,1,1.5])),[.25,.5,1.25],atol=1e-12,rtol=0)
    assert np.array_equal(source_time(dict(time_s=pt,oxygen_m3=pc),0,0),pt)
    assert not np.isfinite(source_time(h,0,100000)).any()
    heats=[]
    for h in load_heats():
        if h["attachment"] not in [1,2,5,7]:continue
        n=len(h["time_s"])
        heats.append({k:v[:600].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==n else v for k,v in h.items()})
    candidates=[(0.,0.),(10.,100.),(30.,400.)]
    config=dict(max_iter=20,max_leaf_nodes=3,min_samples_leaf=20)
    data=ClockData(heats,candidates,config);held=data.groups[0];results={};choices=[]
    for budget in ["state686","state_process688"]:
        p,c=data.select(held,budget);results[budget]=p;choices.append(c)
    data.y[data.g==held]=-1e6
    for budget in results:
        p,c=data.select(held,budget)
        assert np.array_equal(p,results[budget])
        assert c["selected"]==next(r for r in choices if r["budget"]==budget)["selected"]
    # Current/past availability of the clock operator, independent of fitting.
    h=heats[0];cut=400
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    changed["oxygen_m3"][cut+1:]+=1e4;changed["intensity"][cut+1:]+=1e5
    a,b=optical_state(h),optical_state(changed)
    for candidate in candidates:
        ua,ub=source_time(h,*candidate),source_time(changed,*candidate)
        keep=np.isfinite(ua)&np.isfinite(ub)&(np.arange(len(ua))<=cut)&(ua>=10)
        assert keep.any() and np.array_equal(ua[keep],ub[keep])
        xa=sample_available_state(h["time_s"],a,ua[keep],h["time_s"][keep])
        xb=sample_available_state(changed["time_s"],b,ub[keep],h["time_s"][keep])
        assert np.array_equal(xa,xb)
    for row in choices:
        assert held not in row["source_heats"]
        for fold in row["inner_folds"]:
            assert held not in fold["training_heats"] and held not in fold["validation_heats"]
            assert not set(fold["training_heats"])&set(fold["validation_heats"])
    save(out/"choices.json",choices)
    save(out/"checks.json",dict(status="PASS",seconds=time.perf_counter()-start,source_sha256=digest(__file__),
        real_heats=list(data.groups),rows=len(data.y),dimensions=[686,688],candidates=candidates,
        constant_flow_analytic=True,plateau_first_hit=True,k0_no_inverse=True,
        missing_history_kept_nan=True,held_label_prediction_mutation_error=0,
        future_prefix_clock_and_state_mutation_error=0))
    print((out/"checks.json").read_text(encoding="utf8"),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",default="minimal_clock_v1");a=p.parse_args()
    with threadpool_limits(limits=2):main(a.output)
