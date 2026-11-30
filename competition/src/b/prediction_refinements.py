"""Matched causal-filter and information-budget development ablations.

These follow the recorded raw-block and baseline findings. They are exploratory,
and all gas labels remain raw for scoring. No Python figures are drawn.
"""
from __future__ import annotations
import argparse,time,warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from feasibility import (ROOT,LOG,CONFIG,DT,load_heats,base_spectral_features,causal_lags,
                         fit_pls,metrics,digest,save_json)
from representation_study import oxygen_clock


def causal_average(base,tau):
    if tau==0:return base.copy()
    alpha=1-np.exp(-DT/tau)
    result=np.empty_like(base)
    result[0]=base[0]
    state=base[0].astype(np.float64)
    for i in range(1,len(base)):
        state+=alpha*(base[i]-state)
        result[i]=state
    return result


def state(heat,tau):
    raw_base=base_spectral_features(heat)
    filtered=causal_average(raw_base,tau)
    spectrum=filtered[:,:-2]
    mean=spectrum.mean(axis=1,keepdims=True)
    sd=spectrum.std(axis=1,keepdims=True)
    # Current saturation is a quality flag, not temporally smoothed radiance.
    return np.column_stack([(spectrum-mean)/np.maximum(sd,1e-6),mean,sd,raw_base[:,-1]]).astype(np.float32)


def assemble(heats,cache,H):
    offset=int(round(H/DT))
    x=[];y=[];groups=[];times=[];phase=[]
    for h in heats:
        if h["heat"]==CONFIG["blind_heat"]:continue
        end=len(h["time_s"])-offset
        x.append(cache[h["heat"]][:end]);y.append(h["gas"][offset:])
        groups.extend([h["heat"]]*end);times.extend(h["time_s"][:end])
        phase.append(causal_lags(oxygen_clock(h).astype(np.float32))[:end])
    return np.concatenate(x),np.concatenate(y),np.array(groups),np.array(times),np.concatenate(phase)


def choose(x,y,groups):
    scores=[]
    for k in [4,8,12]:
        values=[]
        for train,valid in GroupKFold(3).split(x,y,groups):
            model=fit_pls(x[train],y[train],k)
            pred=np.maximum(model.predict(x[valid]),0)
            scale=np.maximum(y[train].std(axis=0,ddof=1),.01)
            for group in np.unique(groups[valid]):
                mask=groups[valid]==group
                values.append(float(np.mean(np.abs(pred[mask]-y[valid][mask])/scale)))
        scores.append({"components":k,"inner_macro_scaled_mae":float(np.mean(values))})
    return min(scores,key=lambda r:(r["inner_macro_scaled_mae"],r["components"]))["components"],scores


def smoke(heats,out):
    h=next(h for h in heats if h["heat"]=="6C02059")
    changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
    changed["intensity"][201:]+=100000
    checks=[]
    for tau in [0,5,15]:
        a,b=state(h,tau),state(changed,tau)
        error=float(np.max(np.abs(a[:201]-b[:201])))
        if error!=0:raise AssertionError("Causal filter used future observations")
        checks.append({"tau_s":tau,"prefix_max_abs_change":error,"dimension":a.shape[1]})
    cache={h["heat"]:state(h,5) for h in heats}
    x,y,groups,t,phase=assemble(heats,cache,20)
    test=groups=="6C02059";train=~test
    m=fit_pls(x[train],y[train],8);p=m.predict(x[test])
    result={"causality_checks":checks,"horizon_s":20,"held_out_heat":"6C02059",
            "training_heat_ids":sorted(set(groups[train])),"metrics":metrics(y[test],p),
            "extra_inputs_for_this_smoke":"none; pure optical filtered representation",
            "code_sha256":digest(Path(__file__)),"scope":"implementation check, not a final model result"}
    save_json(out/"smoke.json",result)
    pd.DataFrame({"origin_time_s":t[test],"target_time_s":t[test]+20,"co2_true":y[test,0],"co_true":y[test,1],
                  "co2_pred_raw":p[:,0],"co_pred_raw":p[:,1],"co2_pred":np.maximum(p[:,0],0),"co_pred":np.maximum(p[:,1],0)}).to_csv(out/"smoke_predictions.csv",index=False)
    print(result,flush=True)


def evaluate(heats,out):
    started=time.perf_counter()
    design={"scope":"development ablations after observed-block and baseline findings; not untouched final test",
            "filter_time_constants_s":[0,5,15],"filter":"causal exponential average of per-row log spectrum; initialized from first available row",
            "features":"same instantaneous shape/mean/spread/current saturation representation for all three filter variants",
            "PLS_component_grid":[4,8,12],"inner_cv":"3 training-heat folds","outer_cv":"9 held-out heats",
            "horizons_s":[0,20],"label_smoothing":False,"warmup":"initial filter transient retained in primary full-window scores",
            "HGB_inputs":["5s optical PLS scores","current/past oxygen and clock only","5s optical PLS scores plus oxygen/clock"],
            "HGB_parameters":CONFIG["hgb_initial"],"extra_information_declared":True,"code_sha256":digest(Path(__file__))}
    save_json(out/"design.json",design)
    rows=[];predictions=[];choices=[]
    for tau in [0,5,15]:
        cache={h["heat"]:state(h,tau) for h in heats}
        for H in [0,20]:
            x,y,groups,t,phase=assemble(heats,cache,H)
            for held in np.unique(groups):
                fold_start=time.perf_counter();test=groups==held;train=~test
                with warnings.catch_warnings(record=True) as captured:
                    warnings.simplefilter("always");k,inner=choose(x[train],y[train],groups[train])
                    pls=fit_pls(x[train],y[train],k);p=pls.predict(x[test])
                results=[(f"optical_PLS_ewm{tau}","optical_only",p)]
                if tau==5:
                    ztr,zte=pls.transform(x[train]),pls.transform(x[test])
                    for name,tr,te,budget in [
                        ("optical_HGB_ewm5",ztr,zte,"optical_only"),
                        ("oxygen_clock_HGB",phase[train],phase[test],"oxygen_clock"),
                        ("optical_oxygen_HGB_ewm5",np.column_stack([ztr,phase[train]]),
                         np.column_stack([zte,phase[test]]),"optical_plus_oxygen_clock")]:
                        pp=np.empty_like(p)
                        for j in range(2):
                            model=HistGradientBoostingRegressor(random_state=CONFIG["seed"],**CONFIG["hgb_initial"])
                            model.fit(tr,y[train,j]);pp[:,j]=model.predict(te)
                        results.append((name,budget,pp))
                for name,budget,pred in results:
                    for metric in metrics(y[test],pred):
                        rows.append({"model":name,"input_budget":budget,"heat":held,"horizon_s":H,
                                     "components":None if name=="oxygen_clock_HGB" else k,**metric})
                    predictions.append(pd.DataFrame({"model":name,"input_budget":budget,"heat":held,"horizon_s":H,
                        "origin_time_s":t[test],"target_time_s":t[test]+H,"co2_true":y[test,0],"co_true":y[test,1],
                        "co2_pred_raw":pred[:,0],"co_pred_raw":pred[:,1],
                        "co2_pred":np.maximum(pred[:,0],0),"co_pred":np.maximum(pred[:,1],0)}))
                choices.append({"tau_s":tau,"H":H,"heat":held,"components":k,"inner":inner,
                                "warnings":[str(w.message) for w in captured],"seconds":time.perf_counter()-fold_start})
                pd.DataFrame(rows).to_csv(out/"per_heat_metrics.csv",index=False);save_json(out/"choices.json",choices)
                print({"tau_s":tau,"H":H,"heat":held,"components":k,"seconds":time.perf_counter()-fold_start,
                       "PLS_RMSE":[r["rmse"] for r in metrics(y[test],p)]},flush=True)
            del x
        del cache
    pd.concat(predictions,ignore_index=True).to_csv(out/"oof_predictions.csv",index=False)
    macro=pd.DataFrame(rows).groupby(["model","input_budget","horizon_s","gas"],as_index=False)[["mae","rmse","r2"]].mean()
    macro.to_csv(out/"macro_metrics.csv",index=False)
    save_json(out/"run.json",{"status":"complete","elapsed_seconds":time.perf_counter()-started,
              "code_sha256":digest(Path(__file__)),"design_sha256":digest(out/"design.json"),
              "scope":"matched development representations and declared input budgets, not final frozen test"})
    print(macro.to_string(index=False),flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["smoke","evaluate"]);p.add_argument("--output",required=True)
    a=p.parse_args()
    if "/" in a.output or "\\" in a.output or a.output in {".",".."}:raise ValueError("Use new run name")
    out=LOG/a.output;out.mkdir(exist_ok=False)
    heats=load_heats()
    with threadpool_limits(limits=4):
        if a.mode=="smoke":smoke(heats,out)
        else:evaluate(heats,out)


if __name__=="__main__":
    main()
