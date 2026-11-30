"""Small real-data slices plus analytic/boundary checks before full fitting."""
import time
import argparse
import numpy as np
from threadpoolctl import threadpool_limits
from common import (ROOT,STAGE,save,digest,cache_data,load_heats,features,begin)
from q1_stress import rule,apply_injection,interpolate_gap,save_case
from q2_diagnostics import equivalence
from q3_nested import Data,residual_outer,gating_outer
from feasibility import oxygen_spline


def main(output="minimal_v1"):
    start=time.perf_counter();out=begin(output,dict(scope="Four actual heat prefixes, small fitting budget; analytic controls separate"))
    h=load_heats()[0];cut=123
    b={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    b["intensity"][cut+1:]+=1e5;b["oxygen_m3"][cut+1:]+=1e4
    prefix={k:v[:cut+1].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==len(h["time_s"]) else v for k,v in h.items()}
    a,z,p=features(h),features(b),features(prefix)
    for key in a:
        assert np.array_equal(a[key][:cut+1],z[key][:cut+1])
        assert np.array_equal(a[key][:cut+1],p[key])
    # Local-rule implementation and its known duration limitation.
    raw=np.full((41,51),1000.)
    for value in [0.,65535.]:
        const=np.full_like(raw,value);assert np.array_equal(rule(const)[0],const)
    inj,A=apply_injection(raw,np.array([[20,25]]),4.)
    clean,Dp,Tp=rule(inj);_,D,T=rule(raw)
    assert Dp[20,25] and clean[20,25]==1000
    encoded={};save_case(encoded,"check",raw,inj,clean,A,D,Dp,T,Tp)
    capped=raw.copy();capped[20,25]=65535
    assert rule(capped)[0][20,25]==65535
    long=raw.copy();long[18:23,25]*=4
    assert not rule(long)[1][18:23,25].any()
    coherent=raw.copy();coherent[20]*=2
    assert np.array_equal(rule(coherent)[0][20],coherent[20])
    hidden=np.zeros(41,bool);hidden[18:23]=True
    changed=raw.copy();changed[hidden]=9e8
    for method in ["linear","PCHIP"]:
        assert np.array_equal(interpolate_gap(np.arange(41),raw,hidden,0,method),
                              interpolate_gap(np.arange(41),changed,hidden,0,method))
    # Conditional structural identity, not a physical calibration.
    eq1,eq2=equivalence(np.linspace(500,3000,501));assert np.max(abs(eq1-eq2))<1e-12
    t,c=h["time_s"][:200],h["oxygen_m3"][:200]
    fit=oxygen_spline(t,c,10.,.001)
    assert fit["iterations"]<30 and fit["q"].min()>=-1e-10
    assert np.max(abs(fit["c"]-c[0]-fit["primitive"](t)+fit["primitive"](t[0])))<1e-10
    # Four actual short prefixes; outer heat never seen by selection/fitting.
    full=cache_data()
    use=np.isin(full["attachment"],[1,2,5,7])&(full["t"]<150)
    d={k:v[use].copy() for k,v in full.items()}
    held=str(np.unique(d["g"])[0])
    config=dict(max_iter=20,max_leaf_nodes=3,min_samples_leaf=20)
    data=Data(d,0,True,config)
    rp,rb,rc=residual_outer(data,held,"optical93")
    gp,gb,gc=gating_outer(data,held)
    altered={k:v.copy() for k,v in d.items()};altered["y"][altered["g"]==held]=-1e6
    other=Data(altered,0,True,config)
    rp2,rb2,rc2=residual_outer(other,held,"optical93")
    gp2,gb2,gc2=gating_outer(other,held)
    assert np.array_equal(rp,rp2) and np.array_equal(rb,rb2)
    assert np.array_equal(gp,gp2) and np.array_equal(gb,gb2)
    assert np.array_equal(rc["alpha"],rc2["alpha"])
    for r in data.ledger:
        assert held not in r["sources"]
        for cf in r.get("crossfits",[]):
            assert cf["residual_group"] not in cf["baseline_sources"] and held not in cf["baseline_sources"]
    S=tuple(hh for hh in data.groups if hh!=held)
    for source in S:data.profiles[source]=(np.zeros_like(data.z),np.zeros(len(data.y),bool))
    exp,weights,support,scale=data.experts(S,.5)
    assert not support.any() and np.all(weights==0)
    assert np.array_equal(exp,data.pool(S,"fusion95"))
    save(out/"fit_ledger.json",data.ledger)
    save(out/"selection_details.json",dict(residual=rc,gating=gc))
    save(out/"checks.json",dict(status="PASS",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),real_heats=list(data.groups),outer_held=held,
        model_budget=config,features_causal_prefix_max_error=0,
        held_label_mutation_prediction_error=0,source_fits=len(data.ledger),
        Q1_single_spike_repaired=True,Q1_long5frame_blindness_reproduced=True,
        cap_retained=True,coherent_frame_retained=True,hidden_truth_mutation_error=0,
        unsupported_rows_exact_pooled_fallback=True,
        oxygen_integral_consistent=True,structural_identity_error=float(np.max(abs(eq1-eq2)))))
    print((out/"checks.json").read_text(encoding="utf8"),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output",default="minimal_v1");a=parser.parse_args()
    with threadpool_limits(limits=2):main(a.output)
