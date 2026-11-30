"""Development-only causal representation / known-grid grouping ablations.

The study is motivated by the recorded first baseline results. It is explicitly
not a new untouched final test. No installation or Python figure drawing.
"""
from __future__ import annotations
import argparse
import json
import time
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from feasibility import (ROOT,LOG,CONFIG,DT,load_heats,base_spectral_features,causal_lags,
                         fit_pls,metrics,digest,save_json)

VARIANTS=["log_spectrum","shape_brightness","shape_grid_experts","shape_oxygen_clock","oxygen_clock_only"]
COMPONENTS=[4,8,12,24]


def grid_group(heat):
    # Acquisition metadata is available before the first prediction; no label
    # or future entire-heat summary is used to choose the group.
    return "grid_340_1028" if heat["wavelength_nm"][0]>340 else "grid_339_1023"


def oxygen_clock(heat):
    t=heat["time_s"]
    c=heat["oxygen_m3"]
    rows=np.arange(len(t))
    flows=[]
    for width in [4.,10.]:
        previous=np.maximum(rows-int(width/DT),0)
        elapsed=t-t[previous]
        flows.append(np.divide(c-c[previous],elapsed,out=np.zeros_like(c),where=elapsed>0)/10)
    return np.column_stack([t/100,c/1000,*flows])


def features(heat,variant):
    base=base_spectral_features(heat)
    spectral=base[:,:-2]
    if variant=="log_spectrum":
        return causal_lags(base)
    if variant=="oxygen_clock_only":
        return causal_lags(oxygen_clock(heat).astype(np.float32))
    mean=spectral.mean(axis=1,keepdims=True)
    sd=spectral.std(axis=1,keepdims=True)
    shape=(spectral-mean)/np.maximum(sd,1e-6)
    shape=np.column_stack([shape,mean,sd,base[:,-1]])
    if variant=="shape_oxygen_clock":
        shape=np.column_stack([shape,oxygen_clock(heat)])
    return causal_lags(shape.astype(np.float32))


def choose(x,y,groups):
    # Reduced group experts still tune using entirely held-out training heats.
    number=min(3,len(np.unique(groups)))
    if number<2:
        return min(4,x.shape[1]),[{"note":"Only one training heat; no valid group tuning; fixed 4 components"}]
    scores=[]
    for k in COMPONENTS:
        if k>x.shape[1]:continue
        values=[]
        for train,valid in GroupKFold(number).split(x,y,groups):
            model=fit_pls(x[train],y[train],k)
            prediction=np.maximum(model.predict(x[valid]),0)
            scale=np.maximum(y[train].std(axis=0,ddof=1),.01)
            for group in np.unique(groups[valid]):
                mask=groups[valid]==group
                values.append(float(np.mean(np.abs(prediction[mask]-y[valid][mask])/scale)))
        scores.append({"components":k,"inner_macro_scaled_mae":float(np.mean(values))})
    return min(scores,key=lambda r:(r["inner_macro_scaled_mae"],r["components"]))["components"],scores


def assemble(heats,cache,horizon):
    offset=int(round(horizon/DT))
    xs=[];ys=[];groups=[];clocks=[];metadata=[]
    for heat in heats:
        if heat["heat"]==CONFIG["blind_heat"]:continue
        count=len(heat["time_s"])-offset
        xs.append(cache[heat["heat"]][:count])
        ys.append(heat["gas"][offset:])
        groups.extend([heat["heat"]]*count)
        clocks.extend(heat["time_s"][:count])
        metadata.extend([grid_group(heat)]*count)
    return np.concatenate(xs),np.concatenate(ys),np.array(groups),np.array(clocks),np.array(metadata)


def smoke(heats,out):
    chosen=next(h for h in heats if h["heat"]=="6C02059")
    cut=200
    altered={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in chosen.items()}
    altered["intensity"][cut+1:]+=100000
    altered["oxygen_m3"][cut+1:]+=10000
    rows=[]
    for variant in VARIANTS:
        a,b=features(chosen,variant),features(altered,variant)
        error=float(np.max(np.abs(a[:cut+1]-b[:cut+1])))
        if error!=0 or not np.isfinite(a).all():
            raise AssertionError("Causal representation failed")
        rows.append({"variant":variant,"prefix_max_abs_change_after_future_mutation":error,"dimension":a.shape[1]})
    # One genuine completely held-out prediction for the enhanced branch.
    cache={h["heat"]:features(h,"shape_oxygen_clock") for h in heats}
    x,y,groups,clocks,meta=assemble(heats,cache,20)
    test=groups==chosen["heat"];train=~test
    model=fit_pls(x[train],y[train],8);prediction=model.predict(x[test])
    pd.DataFrame({"origin_time_s":clocks[test],"target_time_s":clocks[test]+20,
                  "co2_true":y[test,0],"co_true":y[test,1],
                  "co2_pred_raw":prediction[:,0],"co_pred_raw":prediction[:,1],
                  "co2_pred":np.maximum(prediction[:,0],0),"co_pred":np.maximum(prediction[:,1],0)}).to_csv(out/"smoke_predictions.csv",index=False)
    result={"causality_checks":rows,"single_held_out_heat":chosen["heat"],
            "training_heats":sorted(set(groups[train])),"horizon_s":20,
            "metrics":metrics(y[test],prediction),"extra_input":"current clock and observed cumulative oxygen plus past-only flow averages",
            "code_sha256":digest(Path(__file__)),"scope":"new representation implementation check, not final validation"}
    save_json(out/"smoke.json",result);print(json.dumps(result,ensure_ascii=False),flush=True)


def evaluate(heats,out,variants,horizons):
    start=time.perf_counter();all_rows=[];all_predictions=[];choices=[]
    design={"created_before_variant_results":True,"motivation":"Poor baseline cross-heat performance and two observed wavelength grids; exploratory follow-up to nested_global_v1, not an untouched final test",
            "variants":variants,"horizons_s":horizons,"components":COMPONENTS,
            "model_family":"PLS only; representation and observable-grid grouping ablations",
            "grid_group_source":"actual input wavelength endpoints, not gas labels or future heat summaries",
            "oxygen_clock_rule":"current elapsed time/cumulative oxygen and trailing 4/10s finite differences; first unavailable slope set zero",
            "inner_cv":"up to three training-heat folds; grid experts use only same-grid training heats",
            "negative_map":"same fixed max(0,raw) for every variant","code_sha256":digest(Path(__file__))}
    save_json(out/"design.json",design)
    for variant in variants:
        cache={h["heat"]:features(h,variant) for h in heats}
        for horizon in horizons:
            x,y,groups,clocks,metadata=assemble(heats,cache,horizon)
            for held in np.unique(groups):
                started=time.perf_counter()
                test=groups==held;train=~test
                if variant=="shape_grid_experts":
                    train &= metadata==metadata[test][0]
                with warnings.catch_warnings(record=True) as captured:
                    warnings.simplefilter("always")
                    k,inner=choose(x[train],y[train],groups[train])
                    model=fit_pls(x[train],y[train],k)
                    pred=model.predict(x[test])
                for result in metrics(y[test],pred):
                    all_rows.append({"variant":variant,"heat":held,"horizon_s":horizon,"components":k,
                                     "training_heats":len(np.unique(groups[train])),**result})
                all_predictions.append(pd.DataFrame({"variant":variant,"heat":held,"horizon_s":horizon,
                      "origin_time_s":clocks[test],"target_time_s":clocks[test]+horizon,
                      "co2_true":y[test,0],"co_true":y[test,1],"co2_pred_raw":pred[:,0],"co_pred_raw":pred[:,1],
                      "co2_pred":np.maximum(pred[:,0],0),"co_pred":np.maximum(pred[:,1],0)}))
                choices.append({"variant":variant,"horizon_s":horizon,"heat":held,"components":k,"inner":inner,
                                "training_heat_ids":sorted(set(groups[train])),
                                "warnings":[str(w.message) for w in captured],"seconds":time.perf_counter()-started})
                pd.DataFrame(all_rows).to_csv(out/"per_heat_metrics.csv",index=False)
                save_json(out/"choices.json",choices)
                print(json.dumps({"variant":variant,"H":horizon,"heat":held,"components":k,
                                  "train_heats":len(np.unique(groups[train])),"seconds":time.perf_counter()-started,
                                  "rmse":[r["rmse"] for r in all_rows[-2:]]}),flush=True)
            del x
        del cache
    pd.concat(all_predictions,ignore_index=True).to_csv(out/"oof_predictions.csv",index=False)
    macro=pd.DataFrame(all_rows).groupby(["variant","horizon_s","gas"],as_index=False)[["mae","rmse","r2"]].mean()
    macro.to_csv(out/"macro_metrics.csv",index=False)
    save_json(out/"run.json",{"status":"complete","elapsed_seconds":time.perf_counter()-start,
              "code_sha256":digest(Path(__file__)),"design_sha256":digest(out/"design.json"),
              "scope":"development ablations on reused nine labeled heats; no blind truth scored"})
    print(macro.to_string(index=False),flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["smoke","evaluate"])
    parser.add_argument("--output",required=True)
    parser.add_argument("--variants",nargs="+",choices=VARIANTS,default=VARIANTS)
    parser.add_argument("--horizons",nargs="+",type=float,default=[0,20])
    args=parser.parse_args()
    if "/" in args.output or "\\" in args.output or args.output in {".",".."}:
        raise ValueError("Use a new evidence run name")
    out=LOG/args.output;out.mkdir(exist_ok=False)
    heats=load_heats()
    with threadpool_limits(limits=4):
        if args.mode=="smoke":smoke(heats,out)
        else:evaluate(heats,out,args.variants,args.horizons)


if __name__=="__main__":
    main()
