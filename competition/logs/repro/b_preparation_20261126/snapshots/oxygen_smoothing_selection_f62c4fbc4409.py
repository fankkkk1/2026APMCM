"""Offline blocked validation for integrated nonnegative oxygen-flow splines."""
from __future__ import annotations
import time
from pathlib import Path
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from feasibility import LOG,CONFIG,load_heats,oxygen_spline,digest,save_json


def main():
    started=time.perf_counter()
    out=LOG/"oxygen_smoothing_cv_v1";out.mkdir(exist_ok=False)
    design={"scope":"offline Q2 curve reconstruction, not online feature extraction or true flow validation",
            "spacings_s":CONFIG["flow_knot_candidates_s"],"penalties":CONFIG["flow_penalty_candidates"],
            "heldout_center_fractions":[.05,.25,.5,.8],"heldout_points_per_block":10,
            "common_blocks_for_candidates":True,"metric":"mean of four block RMSE values in m3",
            "scale_leakage_prevention":"replace hidden C by interpolation from retained observations before any numerical update-scale computation; hidden values used only for scoring",
            "selection":"among candidates within 2% of minimum heldout RMSE prefer wider knot spacing then larger penalty",
            "threshold_meaning":"2% is a declared parsimony rule, not statistical equivalence",
            "runtime_warning_rule":"IRLS hitting iteration cap is recorded and excluded from accepted candidate selection",
            "code_sha256":digest(Path(__file__))}
    save_json(out/"design.json",design)
    scores=[];selected=[];curves=[]
    with threadpool_limits(limits=4):
        for heat in load_heats():
            t=heat["time_s"];c=heat["oxygen_m3"];count=len(t)
            blocks=[]
            for fraction in [.05,.25,.5,.8]:
                first=max(1,int(round((count-1)*fraction))-5)
                hidden=np.arange(first,min(first+10,count-1))
                keep=np.ones(count,dtype=bool);keep[hidden]=False
                initial=c.copy();initial[hidden]=np.interp(t[hidden],t[keep],c[keep])
                blocks.append((fraction,hidden,keep,initial))
            heat_rows=[]
            for spacing in CONFIG["flow_knot_candidates_s"]:
                for penalty in CONFIG["flow_penalty_candidates"]:
                    errors=[];caps=0;maxiterations=0
                    for fraction,hidden,keep,initial in blocks:
                        fit=oxygen_spline(t,initial,spacing,penalty,keep)
                        errors.append(float(np.sqrt(np.mean((fit["c"][hidden]-c[hidden])**2))))
                        caps+=fit["iterations"]>=CONFIG["irls_max_iter"]
                        maxiterations=max(maxiterations,fit["iterations"])
                    row={"heat":heat["heat"],"spacing_s":spacing,"penalty":penalty,
                         "mean_block_rmse_m3":float(np.mean(errors)),"block_rmse_m3":errors,
                         "irls_cap_count":int(caps),"max_irls_iterations":maxiterations}
                    heat_rows.append(row);scores.append(row)
            acceptable=[s for s in heat_rows if s["irls_cap_count"]==0]
            if not acceptable:
                selected.append({"heat":heat["heat"],"status":"no_candidate_met_iteration_rule"});continue
            minimum=min(s["mean_block_rmse_m3"] for s in acceptable)
            near=[s for s in acceptable if s["mean_block_rmse_m3"]<=minimum*1.02]
            best=sorted(near,key=lambda s:(-s["spacing_s"],-s["penalty"]))[0]
            fit=oxygen_spline(t,c,best["spacing_s"],best["penalty"])
            selected.append({**best,"status":"selected_offline_reconstruction",
                             "full_fit_rmse_m3":float(np.sqrt(np.mean((fit["c"]-c)**2))),
                             "flow_min_m3_s":float(fit["q"].min()),"flow_max_m3_s":float(fit["q"].max()),
                             "flow_mean_m3_s":float((fit["c"][-1]-fit["c"][0])/(t[-1]-t[0])),
                             "full_fit_irls_iterations":fit["iterations"],
                             "limitations":"Counter interpolation error and numerical consistency, not measured true-flow accuracy"})
            curves.append(pd.DataFrame({"heat":heat["heat"],"time_s":t,"oxygen_observed_m3":c,
                                         "oxygen_fitted_m3":fit["c"],"flow_m3_s":fit["q"]}))
            print(selected[-1],flush=True)
    save_json(out/"candidate_scores.json",scores);save_json(out/"selected_parameters.json",selected)
    if curves:pd.concat(curves,ignore_index=True).to_csv(out/"selected_oxygen_signals.csv",index=False)
    save_json(out/"run.json",{"status":"complete","elapsed_seconds":time.perf_counter()-started,
              "heats":len(selected),"candidate_configurations":len(scores),
              "code_sha256":digest(Path(__file__)),"design_sha256":digest(out/"design.json"),
              "used_for_online_prediction_features":False,"used_for_clock_source_times":False})


if __name__=="__main__":
    main()
