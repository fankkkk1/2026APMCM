"""Small vertical slice for gain, physical penalty and representation controls."""
import argparse
import time
import numpy as np
from threadpoolctl import threadpool_limits
from common import ROOT,STAGE,load_heats,cache_data,begin,save,digest
from q1_gain import gain_methods,METHODS
from q2_curvature import physical_flow,basis,T_SCALE
from q3_representation import make93,cache_representations,representation_data,select_outer


def main(output):
    start=time.perf_counter();out=begin(output,dict(scope="ABC minimal; not all-heat scientific fitting"))
    raw=np.full((137,51),1000.)
    clean=gain_methods(raw)
    for name,(x,D,T,meta) in clean.items():assert np.array_equal(x,raw) and not D.any()
    allcap=np.full_like(raw,65535)
    for name,(x,D,T,meta) in gain_methods(allcap).items():
        assert np.array_equal(x,allcap) and not D.any()
        if name!=METHODS[0]:assert meta["gain_fallback_rows"]==137
    a=raw.copy();a[68,25]=65535
    for _,(x,*_) in gain_methods(a).items():assert x[68,25]==65535
    negative=raw.copy();negative[68,23:28]=250
    for name,(x,D,*_) in gain_methods(negative).items():assert not D[68,23:28].any()
    changed=raw.copy();changed[:38]*=4;changed[99:]*=.25
    a,b=gain_methods(raw),gain_methods(changed)
    for name in METHODS:
        assert np.array_equal(a[name][0][68],b[name][0][68])
        assert np.array_equal(a[name][1][68],b[name][1][68])
    # First-batch actual stress case, exact original-rule replay.
    path=next(iter(sorted((STAGE/"results/injection_v1").glob("cases_*.npz"))))
    with np.load(path) as z:
        ref=z["reference"];case="L1_M4p0";ij=z[case+"_injection_rc"]
        inj=ref.copy();inj[ij[:,0],ij[:,1]]=z[case+"_injection_values"]
        expected=inj.copy();r=z[case+"_repair_rc"];expected[r[:,0],r[:,1]]=z[case+"_repair_values"]
    actual=gain_methods(inj)
    assert np.array_equal(actual[METHODS[0]][0],expected)
    t=np.arange(0,60.5,.5);c=2.17+3.2*t
    f=physical_flow(t,c,5.,1e-4)
    assert np.max(abs(f["q"]-3.2))<1e-7 and np.max(abs(f["c"]-c))<1e-7
    constant_q_error=float(np.max(abs(f["q"]-3.2)))
    constant_C_error=float(np.max(abs(f["c"]-c)))
    design=basis(t,5.);beta=np.linspace(.5,1.5,len(design["knots"])-4)
    r2=float(np.sum((design["rough"]@beta)**2))
    breaks=np.unique(design["knots"]);xx,ww=np.polynomial.legendre.leggauss(6)
    mid=(breaks[:-1]+breaks[1:])/2;half=np.diff(breaks)/2
    nodes=(mid[:,None]+half[:,None]*xx).reshape(-1)
    weights=(half[:,None]*ww).reshape(-1)
    d2=design["basis"].derivative(2)(nodes)@beta
    r6=float(T_SCALE**3*np.sum(weights*d2*d2))
    assert abs(r2-r6)<1e-10*max(1,r6)
    h=load_heats()[0];keep=np.ones(300,bool);keep[110:130]=False
    c=h["oxygen_m3"][:300];t=h["time_s"][:300]
    f=physical_flow(t,c,5.,1e-5,keep)
    bad=c.copy();bad[~keep]=np.nan
    q=physical_flow(t,bad,5.,1e-5,keep)
    assert np.array_equal(f["q"],q["q"]) and f["scale_c"]==q["scale_c"]
    # Test each representation against raw prefix/future mutation and invariants.
    cut=123
    prefix={k:v[:cut+1].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==len(h["time_s"]) else v for k,v in h.items()}
    modified={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    modified["intensity"][cut+1:]+=1e5
    repr_checks=[]
    for delta in [-1.,0.,1.]:
        for variant in ["base93","edge93","quad93","uv93"]:
            full=make93(h,variant,delta);pre=make93(prefix,variant,delta);altered=make93(modified,variant,delta)
            assert np.array_equal(full[:cut+1],pre) and np.array_equal(pre,altered[:cut+1])
            if variant in ["edge93","quad93"]:
                assert np.array_equal(full[:,82:],make93(h,"base93",delta)[:,82:])
            repr_checks.append(dict(variant=variant,delta_nm=delta,prefix_error=0))
    d,banks,_=cache_representations()
    use=np.isin(d["attachment"],[1,2,5,7])&(d["t"]<150)
    subset={k:v[use] for k,v in d.items()};smallbanks={k:v[use] for k,v in banks.items()}
    config=dict(max_iter=20,max_leaf_nodes=3,min_samples_leaf=20)
    data=representation_data(subset,smallbanks,0,config);held=data.groups[0]
    pred,choices=select_outer(data,held)
    changed={k:v.copy() for k,v in subset.items()};changed["y"][changed["g"]==held]=-1e6
    other=representation_data(changed,smallbanks,0,config)
    pred2,choices2=select_outer(other,held)
    for budget in pred:assert np.array_equal(pred[budget],pred2[budget])
    assert [r["selected_CO2_CO"] for r in choices]==[r["selected_CO2_CO"] for r in choices2]
    save(out/"choices.json",choices);save(out/"fit_ledger.json",data.ledger)
    save(out/"checks.json",dict(status="PASS",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),gain_cap_and_negative_coherence=True,
        gain_context_30_frames_checked=True,M0_actual_replay=True,physical_constant_flow_error=constant_q_error,
        physical_constant_C_error=constant_C_error,hidden_prediction_error=float(np.max(abs(f["q"]-q["q"]))),
        gauss2_vs6_difference=abs(r2-r6),hidden_nan_and_scale_invariance=True,
        representation_checks=repr_checks,held_label_mutation_prediction_error=0,
        dimensions={k:v.shape[1] for k,v in banks.items()}))
    print((out/"checks.json").read_text(encoding="utf8"),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",default="minimal_delta2_v1");a=p.parse_args()
    with threadpool_limits(limits=2):main(a.output)
