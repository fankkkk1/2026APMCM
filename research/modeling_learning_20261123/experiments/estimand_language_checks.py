"""Synthetic mathematical targets and interval semantics; not applied evidence."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import t


def main():
    p=argparse.ArgumentParser();p.add_argument("--output-file",type=Path,required=True);args=p.parse_args()
    if args.output_file.exists():raise FileExistsError(args.output_file)
    group_mean=(F(0)+F(10))/2
    individual_mean=(1*F(0)+9*F(10))/10
    assert group_mean==5 and individual_mean==9
    p0=[F(1,10),F(4,5)]
    p1=[2*p/(1-p+2*p) for p in p0]
    conditional_or=[(b/(1-b))/(a/(1-a)) for a,b in zip(p0,p1)]
    a,b=sum(p0)/2,sum(p1)/2
    marginal_or=(b/(1-b))/(a/(1-a))
    assert conditional_or==[F(2),F(2)] and marginal_or==F(583,414)
    # Independent normal-error linear regression with fixed design; estimate sigma from residuals.
    rng=np.random.default_rng(np.random.SeedSequence([20261123,8101]))
    x=np.linspace(0,1,30);design=np.column_stack([np.ones(len(x)),x])
    y=1+2*x+rng.normal(0,.5,len(x))
    q,r=np.linalg.qr(design,mode="reduced")
    beta=np.linalg.solve(r,q.T@y)
    residual=y-design@beta
    df=len(x)-design.shape[1]
    s2=float(residual@residual/df)
    x0=np.array([1.,.5]);h0=float(np.linalg.norm(np.linalg.solve(r.T,x0))**2)
    critical=float(t.ppf(.975,df));mean=float(x0@beta)
    half_mean=critical*math.sqrt(s2*h0)
    half_observation=critical*math.sqrt(s2*(1+h0))
    assert half_observation>half_mean>0 and np.isclose(h0,1/30)
    # Check QR leverage against the simple-regression identity, without an explicit matrix inverse.
    h_formula=1/len(x)+(x0[1]-x.mean())**2/np.sum((x-x.mean())**2)
    assert np.isclose(h0,h_formula,atol=1e-14,rtol=1e-14)
    result={"not_competition_evidence":True,"status":"PASS","script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "different_means":{"group_sizes":[1,9],"group_means":[0,10],"equal_group_target":float(group_mean),"individual_target":float(individual_mean)},
            "conditional_marginal_odds":{"same_stratum_weights_in_both_groups":[.5,.5],"baseline_probabilities":[float(v) for v in p0],"comparison_probabilities":[float(v) for v in p1],"within_stratum_or":[2,2],"marginal_or_exact":str(marginal_or),"marginal_or":float(marginal_or),"limit":"Probabilities define a constructed population; no real causal inference"},
            "lognormal_targets":{"assumed_log_mean":0,"assumed_log_variance":1,"median":1,"mean":math.exp(.5),"limit":"Known lognormal distribution only; not a universal inverse-transform correction"},
            "linear_gaussian_intervals":{"n":len(x),"degrees_of_freedom":df,"x0":x0.tolist(),"estimated_mean":mean,"estimated_noise_variance":s2,"leverage":h0,"mean_confidence_interval_95":[mean-half_mean,mean+half_mean],"new_independent_observation_prediction_interval_95":[mean-half_observation,mean+half_observation],"mean_half_width":half_mean,"prediction_half_width":half_observation,"assumptions":"fixed full-rank design; iid normal homoskedastic errors; future observation independent with same variance; target x0 fixed"}}
    args.output_file.parent.mkdir(parents=True,exist_ok=True)
    args.output_file.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":main()
