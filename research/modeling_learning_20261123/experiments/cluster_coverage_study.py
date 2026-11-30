"""A pre-specified synthetic coverage study. No competition evidence or figures."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.stats import binomtest, norm, t

METHODS = ["iid_row_percentile", "cluster_percentile", "group_mean_t", "known_variance_normal"]


def bootstrap_means(values, rng, resamples, batch):
    output = np.empty(resamples)
    n = len(values)
    for start in range(0, resamples, batch):
        count = min(batch, resamples-start)
        indices = rng.integers(0, n, size=(count,n))
        output[start:start+count] = values[indices].mean(axis=1)
    return output


def wilson(successes, trials):
    interval = binomtest(int(successes), int(trials)).proportion_ci(confidence_level=.95, method="wilson")
    return [float(interval.low), float(interval.high)]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--repetitions",type=int,default=2000)
    parser.add_argument("--resamples",type=int,default=1999)
    parser.add_argument("--batch",type=int,default=128)
    parser.add_argument("--max-seconds",type=float,default=1800)
    parser.add_argument("--seed",type=int,default=20261123)
    parser.add_argument("--groups",type=int,nargs="+",default=[10,30,100])
    parser.add_argument("--rho",type=float,nargs="+",default=[0.0,0.5,0.9])
    args=parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError(args.output_dir)
    if args.repetitions<2 or args.resamples<99 or args.batch<1 or args.seed<0 or not np.isfinite(args.max_seconds) or args.max_seconds<=0 or any(g<2 for g in args.groups) or any(not 0<=r<=1 for r in args.rho):
        raise ValueError("Invalid design")
    if len(set(args.groups))!=len(args.groups) or len({int(round(r*10000)) for r in args.rho})!=len(args.rho):
        raise ValueError("Duplicate condition or random stream identifier")
    args.output_dir.mkdir(parents=True)
    seed, m, alpha = args.seed, 20, .05
    started=dt.datetime.now(dt.timezone.utc).isoformat()
    clock=time.perf_counter()
    source_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    record={"not_competition_evidence":True,"design":"normal random intercept with fixed equal cluster size",
            "target":"unconditional marginal mean=0; independent unit=cluster",
            "started_at_utc":started,"seed":seed,"cluster_size":m,"nominal_coverage":1-alpha,
            "repetitions_requested_per_case":args.repetitions,"bootstrap_resamples":args.resamples,
            "bootstrap_batch":args.batch,"groups":args.groups,"rho":args.rho,
            "max_seconds":args.max_seconds,"methods":METHODS,"script_sha256":source_hash,
            "versions":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__},"cases":[]}
    (args.output_dir/"design.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    deadline_reached=False
    for g in args.groups:
        for rho in args.rho:
            case_id=f"G{g}_rho{rho:g}"
            cover=np.empty((args.repetitions,4),dtype=np.bool_)
            widths=np.empty((args.repetitions,4))
            means=np.empty(args.repetitions)
            sample_ses=np.empty((args.repetitions,2))
            variance=(rho+(1-rho)/m)/g
            q_t=float(t.ppf(1-alpha/2,g-1))
            q_z=float(norm.ppf(1-alpha/2))
            completed=0
            for rep in range(args.repetitions):
                # Stable IDs; traversal order does not define random stream identity.
                ss=np.random.SeedSequence([seed,g,int(round(rho*10000)),rep])
                data_rng,row_rng,cluster_rng=[np.random.default_rng(s) for s in ss.spawn(3)]
                data=np.sqrt(rho)*data_rng.standard_normal((g,1))+np.sqrt(1-rho)*data_rng.standard_normal((g,m))
                if data.shape!=(g,m) or not np.isfinite(data).all():
                    raise ValueError("Data contract")
                flat=data.ravel()
                group_means=data.mean(axis=1)
                mu=float(group_means.mean())
                row_se=float(flat.std(ddof=1)/np.sqrt(g*m))
                group_se=float(group_means.std(ddof=1)/np.sqrt(g))
                row_ci=np.quantile(bootstrap_means(flat,row_rng,args.resamples,args.batch),[alpha/2,1-alpha/2])
                cluster_ci=np.quantile(bootstrap_means(group_means,cluster_rng,args.resamples,args.batch),[alpha/2,1-alpha/2])
                cis=np.array([row_ci,cluster_ci,[mu-q_t*group_se,mu+q_t*group_se],
                              [mu-q_z*np.sqrt(variance),mu+q_z*np.sqrt(variance)]])
                if cis.shape!=(4,2) or not np.isfinite(cis).all() or np.any(cis[:,1]<cis[:,0]):
                    raise ValueError("Interval contract")
                cover[rep]=(cis[:,0]<=0)&(0<=cis[:,1])
                widths[rep]=cis[:,1]-cis[:,0]
                means[rep]=mu
                sample_ses[rep]=[row_se,group_se]
                completed=rep+1
                if rep==0:
                    np.savez_compressed(args.output_dir/f"{case_id}_first_dataset.npz",data=data,intervals=cis)
                if completed%100==0:
                    print(json.dumps({"case":case_id,"completed":completed,"elapsed_seconds":time.perf_counter()-clock}),flush=True)
                if time.perf_counter()-clock>=args.max_seconds:
                    deadline_reached=True
                    break
            cover,widths,means,sample_ses=[v[:completed] for v in [cover,widths,means,sample_ses]]
            metrics_path=args.output_dir/f"{case_id}_metrics.npz"
            np.savez_compressed(metrics_path,covered=cover,width=widths,estimated_mean=means,standard_errors=sample_ses)
            case={"case_id":case_id,"groups":g,"rho":rho,"completed_repetitions":completed,
                  "requested_repetitions":args.repetitions,"theoretical_mean_variance":variance,
                  "empirical_mean_variance":float(means.var(ddof=1)) if completed>1 else None,
                  "mean_row_se":float(sample_ses[:,0].mean()),"mean_group_se":float(sample_ses[:,1].mean()),"methods":{},
                  "metrics_file":metrics_path.name,"metrics_sha256":hashlib.sha256(metrics_path.read_bytes()).hexdigest()}
            for i,method in enumerate(METHODS):
                p=float(cover[:,i].mean())
                case["methods"][method]={"empirical_coverage":p,"coverage_mcse":float(np.sqrt(p*(1-p)/completed)),
                                         "coverage_wilson_95_interval":wilson(cover[:,i].sum(),completed),
                                         "mean_width":float(widths[:,i].mean()),
                                         "mean_width_mcse":float(widths[:,i].std(ddof=1)/np.sqrt(completed)) if completed>1 else None}
            differences=cover[:,1].astype(float)-cover[:,0].astype(float)
            case["paired_cluster_minus_row_coverage"]={"difference":float(differences.mean()),
                                                       "mcse":float(differences.std(ddof=1)/np.sqrt(completed)) if completed>1 else None}
            record["cases"].append(case)
            (args.output_dir/"results.partial.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
            print(json.dumps({"finished_case":case_id,"coverage":{k:v["empirical_coverage"] for k,v in case["methods"].items()},"elapsed_seconds":time.perf_counter()-clock}),flush=True)
            if deadline_reached:
                break
        if deadline_reached:
            break
    record.update(status="budget_stopped" if deadline_reached else "completed",finished_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),elapsed_seconds=time.perf_counter()-clock)
    (args.output_dir/"results.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":record["status"],"cases":len(record["cases"]),"elapsed_seconds":record["elapsed_seconds"]}),flush=True)


if __name__=="__main__":
    main()
