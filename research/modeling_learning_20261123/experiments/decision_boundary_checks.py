"""Exact synthetic algebra checks; no figures and no real competition evidence.

These checks verify four constructed examples, not general statistical coverage,
solver performance, or the scientific validity of a competition model.
"""
from __future__ import annotations

import argparse
import datetime as dt
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def number(value):
    if isinstance(value, F):
        return {"exact": str(value), "float": float(value)}
    if isinstance(value, dict):
        return {str(k): number(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [number(v) for v in value]
    return value


def correlated_scores():
    # E_i = mu + Z + eps_i; independent zero-mean Z and eps_i.
    # Var(Z)=4, Var(eps_i)=1; equal eps means are required for E[s^2]=1.
    k, tau2, sigma2 = 5, F(4), F(1)
    covariance = [[tau2 + (sigma2 if i == j else 0) for j in range(k)] for i in range(k)]
    exact_mean_variance = sum(map(sum, covariance), F(0)) / k**2
    expected_naive_variance = sigma2 / k
    assert exact_mean_variance == tau2 + sigma2 / k == F(21, 5)
    assert exact_mean_variance / expected_naive_variance == 21
    return {"construction": "shared random effect; illustrative, not an exact generic CV covariance model",
            "k": k, "tau_squared": tau2, "sigma_squared": sigma2,
            "variance_of_mean": exact_mean_variance,
            "expected_sample_variance_divided_by_k": expected_naive_variance,
            "variance_ratio": exact_mean_variance / expected_naive_variance}


def big_m():
    # z=1 -> 2*x1-3*x2 <=1, with 0<=x1<=4 and 1<=x2<=3.
    corners = list(itertools.product((F(0), F(4)), (F(1), F(3))))
    lhs_max = max(2*x1-3*x2 for x1, x2 in corners)
    smallest_box_valid_nonnegative_m = max(F(0), lhs_max-1)
    assert lhs_max == 5 and smallest_box_valid_nonnegative_m == 4
    # At the specific point (4,1), inactive z=0 must not exclude this point.
    assert not (F(5) <= 1+3*(1-0))
    assert F(5) <= 1+4*(1-0)
    large_m = F(10**6)
    largest_relaxed_z_at_point = 1-F(4)/large_m
    assert largest_relaxed_z_at_point == F(249999, 250000)
    return {"box_maximum_lhs": lhs_max, "minimum_valid_m_for_box": smallest_box_valid_nonnegative_m,
            "invalid_m": 3, "loose_m": large_m,
            "relaxed_z_upper_at_x_4_1_with_loose_m": largest_relaxed_z_at_point,
            "relaxed_z_upper_at_same_point_with_m_4": 0,
            "limit": "Bound is for this box and implication only; additional constraints may tighten it."}


def information_timing():
    # Buy x before observing demand d. Unit purchase cost 1, shortage cost 4.
    demands, probabilities = [F(1), F(3)], [F(1,2), F(1,2)]
    def loss(x, d):
        return x+4*max(d-x, F(0))
    def expected_loss(x):
        return sum((p*loss(x,d) for p,d in zip(probabilities, demands)), F(0))
    # Piecewise linear over x>=0, with positive slope for x>3; breakpoints suffice.
    candidates = [F(0), F(1), F(3)]
    shared_x = min(candidates, key=expected_loss)
    sp = expected_loss(shared_x)
    ews = sum((p*min(loss(x,d) for x in [F(0), d]) for p,d in zip(probabilities,demands)), F(0))
    mean_demand = sum((p*d for p,d in zip(probabilities,demands)), F(0))
    ev_x = mean_demand
    eev = expected_loss(ev_x)
    assert shared_x == 3 and sp == 3 and ews == 2 and ev_x == 2 and eev == 4
    assert ews <= sp <= eev
    return {"shared_first_stage_x": shared_x, "stochastic_program_cost_sp": sp,
            "perfect_information_cost_ews": ews, "mean_scenario_x": ev_x,
            "mean_scenario_policy_evaluated_under_uncertainty_eev": eev,
            "evpi_for_cost_minimization_sp_minus_ews": sp-ews,
            "vss_eev_minus_sp": eev-sp,
            "limit": "Scenario probabilities and cost are constructed; perfect-information choice is an oracle bound."}


def discrete_cvar():
    losses, probabilities, alpha = [F(0),F(10)], [F(4,5),F(1,5)], F(3,4)
    def objective(eta):
        return eta+sum((p*max(v-eta,F(0)) for p,v in zip(probabilities,losses)),F(0))/(1-alpha)
    # Convex piecewise linear objective; slopes change only at these loss values.
    candidates = losses
    eta = min(candidates, key=objective)
    cvar = objective(eta)
    var = F(0)
    inclusive = sum((p*v for p,v in zip(probabilities,losses) if v>=var),F(0))/sum((p for p,v in zip(probabilities,losses) if v>=var),F(0))
    strict = sum((p*v for p,v in zip(probabilities,losses) if v>var),F(0))/sum((p for p,v in zip(probabilities,losses) if v>var),F(0))
    # Independent tail-mass arithmetic: worst 1/4 contains 1/5 at loss10 and 1/20 at loss0.
    tail_mean = (F(1,5)*10+F(1,20)*0)/F(1,4)
    assert inclusive == 2 and cvar == tail_mean == 8 and strict == 10
    assert objective(F(-1)) > cvar and objective(F(11)) > cvar
    return {"alpha": alpha, "losses": losses, "probabilities": probabilities, "var": var,
            "cvar_minimization_formula": cvar, "cvar_independent_tail_mass_arithmetic": tail_mean,
            "conditional_mean_loss_ge_var": inclusive, "conditional_mean_loss_gt_var": strict,
            "limit": "Atoms at the quantile matter; this does not prescribe a risk preference or confidence level."}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-file",type=Path,required=True)
    args=parser.parse_args()
    if args.output_file.exists():
        raise FileExistsError(args.output_file)
    checks={"correlated_scores":correlated_scores(),"bounded_big_m":big_m(),
            "nonanticipativity_and_information_value":information_timing(),"discrete_cvar":discrete_cvar()}
    sources={name:hashlib.sha256((ROOT/"sources"/name).read_bytes()).hexdigest() for name in ["D01.pdf","D03.html","D05.html","D06.pdf"]}
    record={"not_competition_evidence":True,"construction":"exact rational synthetic examples", "status":"PASS",
            "executed_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "source_sha256":sources,"checks":number(checks)}
    args.output_file.parent.mkdir(parents=True,exist_ok=True)
    args.output_file.write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":record["status"],"check_groups":len(checks),"output":str(args.output_file)},ensure_ascii=False))


if __name__=="__main__":
    main()
