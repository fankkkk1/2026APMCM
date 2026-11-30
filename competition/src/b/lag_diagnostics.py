"""Offline Q2 diagnostic study; no prediction accuracy or true transport labels."""
from __future__ import annotations
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import BSpline
from scipy.optimize import lsq_linear, nnls
from threadpoolctl import threadpool_limits
from feasibility import ROOT, LOG, DT, CONFIG, load_heats, oxygen_spline, lag_profile, digest, save_json


def positive_gas_spline(t, values, spacing=5., penalty=.001):
    knots=np.r_[np.repeat(t[0],4),np.arange(t[0]+spacing,t[-1],spacing),np.repeat(t[-1],4)]
    count=len(knots)-4
    design=BSpline.design_matrix(t,knots,3,extrapolate=False).toarray()
    d2=np.diff(np.eye(count),n=2,axis=0)
    scale=max(float(np.subtract(*np.percentile(values,[75,25]))),.01)
    response=values/scale
    weights=np.ones(len(t))
    objectives=[]
    result=None
    for _ in range(30):
        a=np.vstack([design*np.sqrt(weights[:,None]/len(t)),
                     np.sqrt(penalty/max(1,len(d2)))*d2])
        b=np.r_[response*np.sqrt(weights/len(t)),np.zeros(len(d2))]
        result=lsq_linear(a,b,bounds=(0,np.inf),method="bvls",tol=1e-8,max_iter=300)
        if not result.success:
            raise RuntimeError(result.message)
        residual=design@result.x-response
        absolute=np.abs(residual)
        objective=float(np.where(absolute<=1.345,.5*residual**2,1.345*(absolute-.5*1.345)).mean()
                        +.5*penalty*np.mean((d2@result.x)**2))
        objectives.append(objective)
        weights=np.minimum(1,1.345/np.maximum(absolute,1e-12))
        if len(objectives)>1 and abs(objectives[-1]-objectives[-2])<=1e-7*max(abs(objectives[-2]),1e-12):
            break
    function=BSpline(knots,result.x*scale,3,extrapolate=False)
    return function,{"scale":"per-heat IQR, numerical normalization not noise SD","scale_value":scale,
                     "iterations":len(objectives),"status":int(result.status),"coefficient_min":float(result.x.min())}


def main():
    start=time.perf_counter()
    out=LOG/"lag_diagnostics_v1"
    out.mkdir(exist_ok=False)
    own_config={"scope":"offline descriptive Q2 diagnostics, not true delay validation",
                "parent_config_sha256":digest(LOG/"prototype_config.json"),
                "oxygen":{k:CONFIG[k] for k in ["flow_knot_spacing_s","flow_penalty","huber_delta"]},
                "gas_spline":{"degree":3,"spacing_s":5,"penalty":.001,"scale":"per-heat IQR floor .01","nonnegative_coefficients":True},
                "lag_window_s":90,"step_s":30,"max_lag_s":60,
                "min_source_points":61,"min_raw_gas_updates":8,"min_q_CV":.02,
                "peak_abs_min":.3,"near_peak_tolerance":.05,
                "exclude_from_parameter_fit":"boundary peaks, multiple disjoint near-peak ranges, low correlation",
                "source_and_target_support":"identical number of samples for all lag candidates; reserve 60 s target tail",
                "inverse_lag_fit":"two separate gases; nonnegative weighted LS, equal total weight per eligible heat",
                "limitations":"thresholds are development rules, not p values; all labels used only for offline Q2, never to choose held-out prediction features/horizons"}
    save_json(out/"config.json",own_config)
    curves, summaries, profiles, windows, bins=[],[],[],[],[]
    maxlag=int(round(60/DT)); length=int(round(90/DT))+1; stride=int(round(30/DT))
    with threadpool_limits(limits=CONFIG["threads"]):
        for heat in load_heats():
            t=heat["time_s"]
            fitted=oxygen_spline(t,heat["oxygen_m3"])
            base={"heat":heat["heat"],"time_s":t,"oxygen_observed_m3":heat["oxygen_m3"],
                  "oxygen_fitted_m3":fitted["c"],"oxygen_flow_m3_s":fitted["q"]}
            summary={"heat":heat["heat"],"flow_status":fitted["status"],"flow_iterations":fitted["iterations"],
                     "flow_irls_hit_limit":fitted["iterations"]==CONFIG["irls_max_iter"],
                     "flow_min":float(fitted["q"].min()),"flow_max":float(fitted["q"].max()),
                     "oxygen_fit_rmse_m3":float(np.sqrt(np.mean((fitted["c"]-heat["oxygen_m3"])**2)))}
            if heat["heat"]==CONFIG["blind_heat"]:
                for key in ["co2_observed_m3_s","co_observed_m3_s","co2_smooth_m3_s","co_smooth_m3_s","co2_cumulative_m3","co_cumulative_m3"]:
                    base[key]=np.full(len(t),np.nan)
                curves.append(pd.DataFrame(base)); summaries.append(summary)
                continue
            gases=[]
            for j,gas in enumerate(["CO2","CO"]):
                fun, detail=positive_gas_spline(t,heat["gas"][:,j])
                smooth=fun(t); integral=fun.antiderivative(); total=integral(t)-integral(t[0])
                gases.append((fun,integral,smooth,total))
                prefix="co2" if j==0 else "co"
                base[prefix+"_observed_m3_s"]=heat["gas"][:,j]
                base[prefix+"_smooth_m3_s"]=smooth
                base[prefix+"_cumulative_m3"]=total
                summary[prefix]={"fit":detail,"raw_window_integral_m3":float(np.trapezoid(heat["gas"][:,j],t)),
                                  "smooth_window_integral_m3":float(total[-1]),
                                  "smooth_rmse_to_recorded_flow":float(np.sqrt(np.mean((smooth-heat["gas"][:,j])**2)))}
                for first in range(0,len(t)-length-maxlag+1,stride):
                    indices=np.arange(first,first+length)
                    q=fitted["q"][indices]
                    meanq=float(q.mean())
                    cv=float(q.std(ddof=1)/meanq) if meanq>0 else 0
                    raw_updates=int(np.count_nonzero(np.diff(heat["gas"][indices,j])))
                    meta={"heat":heat["heat"],"gas":gas,"source_start_s":float(t[first]),
                          "source_end_s":float(t[indices[-1]]),"source_n":len(indices),
                          "source_span_s":float(t[indices[-1]]-t[first]),
                          "q_mean_m3_s":meanq,"q_cv":cv,"raw_source_updates":raw_updates}
                    if len(indices)<61 or cv<.02 or raw_updates<8:
                        windows.append({**meta,"status":"insufficient_excitation_or_updates","peak_lag_s":None})
                        continue
                    rho=lag_profile(fitted["q"],smooth,indices,maxlag)
                    for shift,value in enumerate(rho):
                        profiles.append({**meta,"lag_s":shift*DT,"rho":value})
                    if not np.isfinite(rho).any():
                        windows.append({**meta,"status":"numerically_degenerate","peak_lag_s":None})
                        continue
                    peak=int(np.nanargmax(np.abs(rho))); maximum=float(abs(rho[peak]))
                    near=np.flatnonzero(np.isfinite(rho)&(np.abs(rho)>=maximum-.05))
                    groups=int(1+np.count_nonzero(np.diff(near)>1)) if len(near) else 0
                    width=float((near[-1]-near[0])*DT) if len(near) else 0
                    status=("low_correlation" if maximum<.3 else "boundary_peak" if peak in [0,maxlag]
                            else "multiple_near_peaks" if groups>1 else "eligible_local_candidate")
                    windows.append({**meta,"status":status,"peak_lag_s":peak*DT,"peak_rho":float(rho[peak]),
                                    "peak_abs":maximum,"near_min_s":float(near[0]*DT),
                                    "near_max_s":float(near[-1]*DT),"near_width_s":width,"near_components":groups})
            # Four required oxygen-gas relationships: retain parametric curves,
            # and summarize complete fixed-volume intervals without zero division.
            c=fitted["c"]
            edges=np.r_[c[0],np.arange(np.ceil((c[0]+1e-8)/250)*250,c[-1],250),c[-1]]
            for low,high in zip(edges[:-1],edges[1:]):
                if high-low<=1e-6:continue
                unique_c,first_indices=np.unique(c,return_index=True)
                ta,tb=np.interp([low,high],unique_c,t[first_indices])
                if tb-ta<=0:continue
                row={"heat":heat["heat"],"oxygen_low_m3":float(low),"oxygen_high_m3":float(high),
                     "time_start_s":float(ta),"time_end_s":float(tb),"oxygen_increment_m3":float(high-low)}
                for j,prefix in enumerate(["co2","co"]):
                    _,primitive,_,_=gases[j]
                    delta=float(primitive(tb)-primitive(ta))
                    row[prefix+"_mean_flow_m3_s"]=delta/(tb-ta)
                    row[prefix+"_gas_volume_increment_m3"]=delta
                    row[prefix+"_gas_to_oxygen_volume_ratio"]=delta/(high-low)
                bins.append(row)
            curves.append(pd.DataFrame(base));summaries.append(summary)
            print(json.dumps({"event":"q2_heat_complete","heat":heat["heat"],"flow_min":summary["flow_min"],
                              "flow_max":summary["flow_max"],"windows_so_far":len(windows)}),flush=True)
    frame=pd.DataFrame(windows)
    fits=[]
    for gas in ["CO2","CO"]:
        selected=frame[(frame.gas==gas)&(frame.status=="eligible_local_candidate")].copy()
        result={"gas":gas,"eligible_windows":len(selected),"heats":sorted(selected.heat.unique())}
        if len(selected)<3 or selected.heat.nunique()<2:
            result.update(status="insufficient_information",tau0_s=None,k_m3=None)
        else:
            relative=selected.peak_abs.to_numpy()**2/(1+selected.near_width_s.to_numpy()/90)
            selected["raw_weight"]=relative
            total=selected.groupby("heat").raw_weight.transform("sum").to_numpy()
            weight=relative/total
            q=selected.q_mean_m3_s.to_numpy();response=selected.peak_lag_s.to_numpy()
            qref=float(np.median(q));a=np.column_stack([np.ones(len(q)),qref/q])
            coefficients,resnorm=nnls(a*np.sqrt(weight[:,None]),response*np.sqrt(weight))
            predicted=a@coefficients
            result.update(status="descriptive_fit_only",tau0_s=float(coefficients[0]),k_m3=float(coefficients[1]*qref),
                          q_min_m3_s=float(q.min()),q_max_m3_s=float(q.max()),
                          scaled_design_condition=float(np.linalg.cond(a*np.sqrt(weight[:,None]))),
                          weighted_rmse_s=float(np.sqrt(np.average((predicted-response)**2,weights=weight))),
                          parameter_bound_hit=bool(np.any(coefficients<1e-9)),
                          window_weighting="equal total weight per heat; within heat rho^2/(1+width/window)")
        fits.append(result)
    pd.concat(curves,ignore_index=True).to_csv(out/"continuous_signals.csv",index=False)
    frame.to_csv(out/"local_lag_windows.csv",index=False)
    pd.DataFrame(profiles).to_csv(out/"lag_profiles.csv",index=False)
    pd.DataFrame(bins).to_csv(out/"oxygen_gas_relationship_bins.csv",index=False)
    save_json(out/"per_heat_smoothing.json",summaries)
    save_json(out/"effective_delay_fits.json",fits)
    counts=frame.groupby(["gas","status"]).size().reset_index(name="windows")
    counts.to_csv(out/"window_status_counts.csv",index=False)
    save_json(out/"run.json",{"status":"complete","elapsed_seconds":time.perf_counter()-start,
              "code_sha256":digest(Path(__file__)),"parent_code_sha256":digest(ROOT/"competition/src/b/feasibility.py"),
              "config_sha256":digest(out/"config.json"),"fits":fits,
              "limitations":["Local candidate peaks do not establish physical transport truth",
                             "No confidence intervals claimed","All labels used offline; this output does not set held-out prediction horizons"]})
    print(counts.to_string(index=False));print(json.dumps(fits,ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
