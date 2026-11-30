"""Causal oxygen-progress clock: bounded forward-consistency development study.

Outputs use the receiving sensor's volume-flow scale. They are not independently
validated source volume flow, nor a conservation-law inversion.
"""
from __future__ import annotations
import argparse
import time
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from feasibility import ROOT,LOG,CONFIG,DT,load_heats,base_spectral_features,fit_pls,metrics,digest,save_json

CANDIDATES=[(tau,k) for tau in [0.,10.] for k in [0.,25.,50.,100.,150.]]


def generalized_inverse(t,cumulative,query):
    """First-hit inverse of a nondecreasing piecewise-linear recorded counter.

    Do not collapse duplicate cumulative levels: interpolation after a plateau
    must use the *last* plateau point immediately before the next rise.
    """
    query=np.asarray(query,dtype=float)
    result=np.full(query.shape,np.nan)
    valid=np.isfinite(query)&(query>=cumulative[0]-1e-9)&(query<=cumulative[-1]+1e-9)
    z=np.clip(query[valid],cumulative[0],cumulative[-1])
    right=np.searchsorted(cumulative,z,side="left")
    right=np.minimum(right,len(t)-1)
    left=np.maximum(right-1,0)
    span=cumulative[right]-cumulative[left]
    fraction=np.divide(z-cumulative[left],span,out=np.zeros_like(z),where=span>0)
    result[valid]=t[left]+fraction*(t[right]-t[left])
    return result


def source_time(heat,tau0,k):
    t,c=heat["time_s"],heat["oxygen_m3"]
    if np.any(np.diff(c)<0):
        raise ValueError("Clock requires nondecreasing available cumulative counter")
    shifted=t-tau0
    if k==0:
        u=shifted.copy()
        u[shifted<t[0]]=np.nan
    else:
        prior_c=np.interp(shifted,t,c,left=np.nan,right=np.nan)
        u=generalized_inverse(t,c,prior_c-k)
        u=np.minimum(u,shifted)
    return u


def optical_state(heat):
    base=base_spectral_features(heat)
    optical=base[:,:-2]
    mean=optical.mean(axis=1,keepdims=True)
    sd=optical.std(axis=1,keepdims=True)
    return np.column_stack([(optical-mean)/np.maximum(sd,1e-6),mean,sd,base[:,-1]]).astype(np.float32)


def sample_available_state(t,state,u,receipt_t):
    """Only linear brackets at or before the receipt decision may be used."""
    right=np.searchsorted(t,u,side="left")
    right=np.minimum(right,len(t)-1)
    left=np.maximum(right-1,0)
    if np.any(t[right]>receipt_t+1e-9):
        raise AssertionError("A future optical bracket entered a current receipt pair")
    span=t[right]-t[left]
    fraction=np.divide(u-t[left],span,out=np.zeros_like(u),where=span>0)
    return ((1-fraction[:,None])*state[left]+fraction[:,None]*state[right]).astype(np.float32)


def assemble(heats,candidates=CANDIDATES):
    all_x={candidate:[] for candidate in candidates}
    ys=[];groups=[];receipts=[];sources={candidate:[] for candidate in candidates}
    supports=[]
    for heat in heats:
        state=optical_state(heat)
        us={candidate:source_time(heat,*candidate) for candidate in candidates}
        valid=np.logical_and.reduce([np.isfinite(u)&(u>=10) for u in us.values()])
        if not valid.any():raise ValueError(f"No common receipt support: {heat['heat']}")
        v=heat["time_s"][valid]
        for candidate,u in us.items():
            all_x[candidate].append(sample_available_state(heat["time_s"],state,u[valid],v))
            sources[candidate].extend(u[valid])
        ys.append(heat["gas"][valid]);groups.extend([heat["heat"]]*len(v));receipts.extend(v)
        supports.append({"heat":heat["heat"],"n_receipts":len(v),"first_receipt_s":float(v[0]),
                         "last_receipt_s":float(v[-1]),"same_for_all_candidates":True})
    return ({c:np.concatenate(parts) for c,parts in all_x.items()},np.concatenate(ys),
            np.array(groups),np.array(receipts),{c:np.array(v) for c,v in sources.items()},supports)


def structural_checks(heats):
    t=np.arange(0,200.5,DT);synthetic={"time_s":t,"oxygen_m3":2+5*t}
    u=source_time(synthetic,10,100)
    valid=np.isfinite(u)
    error=float(np.max(np.abs(u[valid]-(t[valid]-30))))
    if error>1e-10:raise AssertionError("Constant-flow analytic limit failed")
    pt=np.array([0.,.5,1.,1.5,2.])
    pc=np.array([0.,1.,1.,2.,3.])
    expected=np.array([.25,.5,1.25])
    actual=generalized_inverse(pt,pc,np.array([.5,1.,1.5]))
    if not np.allclose(actual,expected,atol=1e-12,rtol=0):
        raise AssertionError("Plateau inverse is incorrect")
    if np.isfinite(source_time(synthetic,0,100000)).any():
        raise AssertionError("Missing source history was fabricated")
    heat=next(h for h in heats if h["heat"]=="6C02059")
    cut=400
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in heat.items()}
    changed["oxygen_m3"][cut+1:]+=10000
    changed["intensity"][cut+1:]+=100000
    state_a,state_b=optical_state(heat),optical_state(changed)
    worst_u=0.;worst_x=0.;counts=[]
    for candidate in CANDIDATES:
        a,b=source_time(heat,*candidate),source_time(changed,*candidate)
        valid=np.isfinite(a)&np.isfinite(b)&(np.arange(len(a))<=cut)&(a>=10)
        if valid.any():
            worst_u=max(worst_u,float(np.max(np.abs(a[valid]-b[valid]))))
            xa=sample_available_state(heat["time_s"],state_a,a[valid],heat["time_s"][valid])
            xb=sample_available_state(changed["time_s"],state_b,b[valid],changed["time_s"][valid])
            worst_x=max(worst_x,float(np.max(np.abs(xa-xb))))
        counts.append(int(valid.sum()))
    if worst_u!=0 or worst_x!=0:raise AssertionError("Future input changed a past clock pair")
    return {"constant_flow_analytic_max_abs_s":error,"constant_flow_definition":"q=5 m3/s, tau0=10s, k=100m3 gives total 30s",
            "plateau_queries":[.5,1.,1.5],"plateau_inverse_actual":actual.tolist(),
            "plateau_inverse_expected":expected.tolist(),"missing_history_all_nan":True,
            "future_perturbation_source_time_max_abs_s":worst_u,
            "future_perturbation_optical_pair_max_abs":worst_x,"valid_prefix_counts_by_candidate":counts,
            "scope":"Constructed/structural checks, not empirical physical delay truth"}


def smoke(heats,out):
    checks=structural_checks(heats)
    all_x,y,groups,v,us,support=assemble(heats)
    held="6C02059";test=groups==held;train=~test
    rows=[];predictions=[]
    for candidate in [(0.,0.),(0.,100.)]:
        x=all_x[candidate];model=fit_pls(x[train],y[train],8);p=model.predict(x[test])
        for result in metrics(y[test],p):
            rows.append({"tau0_s":candidate[0],"k_m3":candidate[1],**result})
        predictions.append(pd.DataFrame({"tau0_s":candidate[0],"k_m3":candidate[1],"receipt_time_s":v[test],
             "source_time_s":us[candidate][test],"co2_true":y[test,0],"co_true":y[test,1],
             "co2_pred_raw":p[:,0],"co_pred_raw":p[:,1],"co2_pred":np.maximum(p[:,0],0),"co_pred":np.maximum(p[:,1],0)}))
    pd.concat(predictions,ignore_index=True).to_csv(out/"smoke_predictions.csv",index=False)
    result={"checks":checks,"common_support":support,"held_out_heat":held,
            "training_heats":sorted(set(groups[train])),"metrics":rows,
            "code_sha256":digest(Path(__file__)),"scope":"Bounded forward-observation implementation; not source-flow or future-arrival truth"}
    save_json(out/"smoke.json",result);print(result,flush=True)


def evaluate(heats,out):
    start=time.perf_counter()
    design={"candidates":[{"tau0_s":a,"k_m3":b} for a,b in CANDIDATES],"fixed_PLS_components":8,
            "optical_state":"instantaneous spectral log-shape, mean, spread, saturation fraction; no long history, current time, oxygen value or gas input to response map",
            "source_clock":"counter-based first-hit piecewise-linear inverse, with correct plateau-rise brackets",
            "evaluation":"same receiving-clock samples for all candidates; nine outer held-out heats; three training-group folds select clock",
            "minimum_source_history_s":10,"near_optimal_rule":"inner macro scaled-MAE <= 1.05 times observed minimum, descriptive not confidence",
            "nonnegative_mapping":"same max(0,raw) for every candidate","code_sha256":digest(Path(__file__)),
            "scope":"development follow-up; clock requires known current/past cumulative oxygen; sensor-scale proxy only"}
    save_json(out/"design.json",design)
    all_x,y,groups,v,us,support=assemble(heats)
    save_json(out/"common_support.json",support)
    rows=[];choices=[];predictions=[]
    for held in np.unique(groups):
        started=time.perf_counter();test=groups==held;train=~test
        tuning=[]
        for candidate,x in all_x.items():
            losses=[]
            for fit_idx,val_idx in GroupKFold(3).split(x[train],y[train],groups[train]):
                train_x=x[train];train_y=y[train];train_groups=groups[train]
                model=fit_pls(train_x[fit_idx],train_y[fit_idx],8)
                p=np.maximum(model.predict(train_x[val_idx]),0)
                scale=np.maximum(train_y[fit_idx].std(axis=0,ddof=1),.01)
                for g in np.unique(train_groups[val_idx]):
                    mask=train_groups[val_idx]==g
                    losses.append(float(np.mean(np.abs(p[mask]-train_y[val_idx][mask])/scale)))
            tuning.append({"tau0_s":candidate[0],"k_m3":candidate[1],"inner_macro_scaled_mae":float(np.mean(losses))})
        best=min(tuning,key=lambda r:(r["inner_macro_scaled_mae"],r["tau0_s"],r["k_m3"]))
        selected=(best["tau0_s"],best["k_m3"])
        near=[c for c in tuning if c["inner_macro_scaled_mae"]<=1.05*best["inner_macro_scaled_mae"]]
        for label,candidate in [("zero_clock_baseline",(0.,0.)),("selected_progress_clock",selected)]:
            x=all_x[candidate]
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always");model=fit_pls(x[train],y[train],8);p=model.predict(x[test])
            for result in metrics(y[test],p):
                rows.append({"heat":held,"model":label,"tau0_s":candidate[0],"k_m3":candidate[1],
                             "first_receipt_s":float(v[test][0]),**result})
            predictions.append(pd.DataFrame({"heat":held,"model":label,"tau0_s":candidate[0],"k_m3":candidate[1],
                "receipt_time_s":v[test],"source_time_s":us[candidate][test],"co2_true":y[test,0],"co_true":y[test,1],
                "co2_pred_raw":p[:,0],"co_pred_raw":p[:,1],"co2_pred":np.maximum(p[:,0],0),"co_pred":np.maximum(p[:,1],0)}))
        choices.append({"heat":held,"selected":best,"near_optimal":near,"all_candidates":tuning,
                        "train_heat_ids":sorted(set(groups[train])),"seconds":time.perf_counter()-started})
        pd.DataFrame(rows).to_csv(out/"per_heat_metrics.csv",index=False);save_json(out/"clock_choices.json",choices)
        print({"event":"clock_outer_fold","heat":held,"choice":best,"near_count":len(near),
               "seconds":time.perf_counter()-started},flush=True)
    pd.concat(predictions,ignore_index=True).to_csv(out/"oof_predictions.csv",index=False)
    macro=pd.DataFrame(rows).groupby(["model","gas"],as_index=False)[["mae","rmse","r2"]].mean()
    macro.to_csv(out/"macro_metrics.csv",index=False)
    save_json(out/"run.json",{"status":"complete","elapsed_seconds":time.perf_counter()-start,
              "code_sha256":digest(Path(__file__)),"design_sha256":digest(out/"design.json"),
              "scope":"Causal receiver-clock development consistency, not independently validated physical delay or source volume-flow truth"})
    print(macro.to_string(index=False),flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["smoke","evaluate"])
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    if "/" in args.output or "\\" in args.output or args.output in {".",".."}:raise ValueError("Use new run name")
    out=LOG/args.output;out.mkdir(exist_ok=False)
    heats=load_heats()
    with threadpool_limits(limits=4):
        if args.mode=="smoke":smoke(heats,out)
        else:evaluate(heats,out)


if __name__=="__main__":
    main()
