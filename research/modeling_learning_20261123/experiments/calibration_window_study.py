"""Synthetic calibration/design example; no real data, CI claims or figures."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import least_squares,lsq_linear

SCALES=np.array([3.,1.,3.])  # dimensional reference: 3 m, 1/s, 3 m, not true parameters.
LOWER=np.array([0.,.01,0.]);UPPER=np.array([10.,10.,10.])


def model(p,t):return p[0]*np.exp(-p[1]*t)+p[2]


def jacobian(p,t):
    e=np.exp(-p[1]*t)
    return np.column_stack([e,-p[0]*t*e,np.ones_like(t)])


def analyze_window(t,y,sigma,starts,profile_k):
    runs=[]
    candidates=[]
    for i,start in enumerate(starts):
        fit=least_squares(lambda p:(model(p,t)-y)/sigma,start,jac=lambda p:jacobian(p,t)/sigma,
                          bounds=(LOWER,UPPER),x_scale=SCALES,method="trf",max_nfev=2000,
                          ftol=1e-10,xtol=1e-10,gtol=1e-10)
        r={"start_index":i,"start":start.tolist(),"success":bool(fit.success),"status":int(fit.status),
           "message":str(fit.message),"nfev":int(fit.nfev)}
        if fit.success:
            if fit.x is None or fit.x.shape!=(3,) or not np.isfinite(fit.x).all():raise ValueError("Invalid converged candidate")
            p=fit.x.copy()
            violation=max(float(np.max(LOWER-p)),float(np.max(p-UPPER)),0.)
            if violation>1e-8:raise ValueError("Original bound violation")
            rss=float(np.sum((model(p,t)-y)**2))
            if not np.isclose(2*fit.cost,rss/sigma**2,rtol=1e-10,atol=1e-10):raise ValueError("Objective mismatch")
            r.update(parameters=p.tolist(),rss_m2=rss,maximum_bound_violation=violation)
            candidates.append((rss,p))
        runs.append(r)
    if not candidates:raise RuntimeError("No converged candidate; no fabricated fit")
    best_rss,best=min(candidates,key=lambda pair:pair[0])
    profiles=[]
    for k in profile_k:
        design=np.column_stack([np.exp(-k*t),np.ones_like(t)])
        fit=lsq_linear(design,y,bounds=(np.zeros(2),np.full(2,10.)),tol=1e-12,max_iter=1000)
        if not fit.success:raise RuntimeError("Conditional linear fit did not converge")
        if fit.x is None or fit.x.shape!=(2,) or not np.isfinite(fit.x).all():raise ValueError("Missing conditional candidate")
        p=np.array([fit.x[0],k,fit.x[1]])
        rss=float(np.sum((model(p,t)-y)**2))
        if np.any(p<LOWER-1e-8) or np.any(p>UPPER+1e-8):raise ValueError("Profile bound violation")
        profiles.append({"A_m":p[0],"k_per_s":k,"C_m":p[2],"rss_m2":rss,"prediction_at_10s_m":float(model(p,np.array([10.]))[0])})
    best_observed_rss=min(best_rss,min(r["rss_m2"] for r in profiles))
    slack=len(t)*sigma**2
    near=[r for r in profiles if r["rss_m2"]<=best_observed_rss+slack]
    # Include the best converged candidate, not only discrete grid points.
    prediction_values=[r["prediction_at_10s_m"] for r in near]+[float(model(best,np.array([10.]))[0])]
    j=jacobian(best,t)*SCALES/sigma
    singular=np.linalg.svd(j,compute_uv=False)
    tol=max(j.shape)*np.finfo(float).eps*singular[0]
    result={"best_converged_parameters":{"A_m":best[0],"k_per_s":best[1],"C_m":best[2]},
            "best_converged_rss_m2":best_rss,"rmse_on_calibration_m":float(np.sqrt(best_rss/len(t))),
            "prediction_at_10s_m":float(model(best,np.array([10.]))[0]),
            "starts":len(starts),"converged_starts":len(candidates),"nonconverged_starts":len(starts)-len(candidates),
            "dimensionless_jacobian_singular_values_at_best":singular.tolist(),
            "dimensionless_jacobian_condition_at_best":float(singular[0]/singular[-1]),
            "numerical_jacobian_rank_at_best":int(np.sum(singular>tol)),"rank_threshold":float(tol),
            "profile_grid_count":len(profile_k),"near_fit_profile_count":len(near),
            "near_fit_rss_slack_m2":slack,"near_fit_rule":"RSS <= best observed RSS + N*sigma^2; illustrative tolerance, not a confidence level",
            "sampled_near_fit_prediction_at_10s_m_range":[min(prediction_values),max(prediction_values)],
            "optimization_scope":"Best of finite starts and a finite conditional profile; no general global optimum proof",
            "runs":runs}
    return result,profiles


def main():
    p=argparse.ArgumentParser();p.add_argument("--output-dir",type=Path,required=True);args=p.parse_args()
    if args.output_dir.exists():raise FileExistsError(args.output_dir)
    args.output_dir.mkdir(parents=True)
    true=np.array([2.,.8,1.]);sigma=.02;n=30
    root=np.random.SeedSequence([20261123,7001]);data_rng,start_rng=[np.random.default_rng(s) for s in root.spawn(2)]
    noise=data_rng.normal(0,sigma,n)
    starts=np.column_stack([start_rng.uniform(.1,5,24),10**start_rng.uniform(-2,1,24),start_rng.uniform(.1,5,24)])
    grid=np.geomspace(.01,10,121)
    plan={"not_competition_evidence":True,"saved_before_computation_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
          "model":"y(t)=A*exp(-k*t)+C","units":{"time":"s","A_C_response":"m","k":"1/s","rss":"m^2"},
          "data_generator_only_parameters":true.tolist(),"noise_sd_m":sigma,"points_per_design":n,
          "observation_windows_s":[[0,.1],[0,5]],"target_time_s":10,"parameter_lower":LOWER.tolist(),"parameter_upper":UPPER.tolist(),
          "reference_scales_not_true_parameters":SCALES.tolist(),"multistart_count":len(starts),"fixed_profile_k_grid":grid.tolist(),
          "near_fit_rule":"RSS slack=N*sigma^2, descriptive only; no confidence interval or full profile enclosure",
          "paired_design":"Same fixed noise vector and starts in both observation designs; not independent replications",
          "budget_scope":"Different observation duration is not a free improvement or a fair fixed-decision-time predictor contest",
          "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"versions":{"numpy":np.__version__,"scipy":scipy.__version__}}
    (args.output_dir/"design.json").write_text(json.dumps(plan,indent=2)+"\n",encoding="utf-8")
    results={"design":plan,"windows":{}}
    for name,end in [("short",.1),("long",5.)]:
        times=np.linspace(0,end,n)
        y=model(true,times)+noise
        data=args.output_dir/f"{name}_observations.csv"
        np.savetxt(data,np.column_stack([times,y]),delimiter=",",header="time_s,response_m",comments="")
        r,profiles=analyze_window(times,y,sigma,starts,grid)
        normalized_true=jacobian(true,times)*SCALES/sigma
        true_singular=np.linalg.svd(normalized_true,compute_uv=False)
        r["dimensionless_jacobian_condition_at_simulator_truth"]=float(true_singular[0]/true_singular[-1])
        converted=true.copy();converted[1]*=60
        converted_scales=SCALES.copy();converted_scales[1]*=60
        normalized_minutes=jacobian(converted,times/60)*converted_scales/sigma
        if not np.allclose(normalized_minutes,normalized_true,rtol=1e-13,atol=1e-13):raise AssertionError("Unit conversion changed scaled sensitivity")
        r["unit_conversion_normalized_jacobian_max_difference"]=float(np.max(np.abs(normalized_minutes-normalized_true)))
        r["source_csv_sha256"]=hashlib.sha256(data.read_bytes()).hexdigest()
        profile_file=args.output_dir/f"{name}_conditional_profile.csv"
        with profile_file.open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=list(profiles[0]));w.writeheader();w.writerows(profiles)
        r["profile_csv_sha256"]=hashlib.sha256(profile_file.read_bytes()).hexdigest()
        r["true_response_at_10s_m_simulator_only"]=float(model(true,np.array([10.]))[0])
        results["windows"][name]=r
    results["status"]="completed"
    (args.output_dir/"results.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    for name,r in results["windows"].items():
        print(json.dumps({"window":name,**{k:v for k,v in r.items() if k in ["best_converged_parameters","rmse_on_calibration_m","prediction_at_10s_m","sampled_near_fit_prediction_at_10s_m_range","dimensionless_jacobian_condition_at_best","converged_starts"]}}))


if __name__=="__main__":main()
