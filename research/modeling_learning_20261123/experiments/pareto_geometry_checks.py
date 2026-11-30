"""Exact two-objective geometry examples; no evolutionary solver or figures."""
from fractions import Fraction as F
import argparse
import datetime as dt
import hashlib
import itertools
import json
from math import sqrt
from pathlib import Path


def nondominated(points):
    # All objectives minimized; exact rational comparisons for this finite set.
    unique=sorted(set(points))
    return [p for p in unique if not any(all(a<=b for a,b in zip(q,p)) and any(a<b for a,b in zip(q,p)) for q in unique)]


def hv_sweep(points,reference):
    if any(any(p[j]>=reference[j] for j in range(2)) for p in points):
        raise ValueError("Reference must be strictly worse in both coordinates here")
    front=nondominated(points)
    total=F(0)
    for i,p in enumerate(front):
        next_x=front[i+1][0] if i+1<len(front) else reference[0]
        total+=(next_x-p[0])*(reference[1]-p[1])
    return total


def hv_inclusion_exclusion(points,reference):
    # Independent area calculation, suitable only for tiny sets.
    area=F(0)
    for size in range(1,len(points)+1):
        for subset in itertools.combinations(points,size):
            left=max(p[0] for p in subset)
            bottom=max(p[1] for p in subset)
            area+=(-1)**(size+1)*(reference[0]-left)*(reference[1]-bottom)
    return area


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-file",type=Path,required=True)
    args=parser.parse_args()
    if args.output_file.exists(): raise FileExistsError(args.output_file)
    a,b,c,d=[tuple(map(F,p)) for p in [(0,3),(2,2),(3,0),(3,3)]]
    front=nondominated([a,b,c,d,a])
    assert front==[a,b,c]
    selected=set()
    for i in range(101):
        w=F(i,100)
        scores=[w*p[0]+(1-w)*p[1] for p in front]
        selected.update(p for p,s in zip(front,scores) if s==min(scores))
    assert b not in selected
    # Analytic note: min(3*w,3*(1-w))<=3/2<2=B score for every w in [0,1].
    epsilon_pick=min((p for p in front if p[1]<=2),key=lambda p:p[0])
    assert epsilon_pick==b
    ref=(F(4),F(4))
    full=hv_sweep(front,ref)
    independent=hv_inclusion_exclusion(front,ref)
    endpoints=hv_sweep([a,c],ref)
    assert full==independent==8 and endpoints==7
    assert hv_sweep(front+[a,b],ref)==full
    affine=lambda p:(3*p[0]+1,2*p[1]-5)
    assert hv_sweep(list(map(affine,front)),affine(ref))==6*full
    u,v=(F(1),F(3)),(F(2),F(2))
    r1,r2=(F(4),F(4)),(F(4),F(10))
    first=[hv_sweep([u],r1),hv_sweep([v],r1)]
    second=[hv_sweep([u],r2),hv_sweep([v],r2)]
    assert first==[3,4] and second==[21,16]
    igd_to_true_finite=(0+sqrt(5)+0)/3
    igd_to_incomplete_reference=0
    result={"not_competition_evidence":True,"status":"PASS","orientation":"both objectives minimized",
            "executed_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
            "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "front":[[float(x) for x in p] for p in front],
            "weighted_sum_never_selects_middle_point":"analytic inequality in source comment and study note; grid is only a finite check",
            "epsilon_constraint_pick":[float(x) for x in epsilon_pick],
            "hypervolume":{"reference":[4,4],"full_front":float(full),"independent_inclusion_exclusion":float(independent),"endpoints_only":float(endpoints),"duplicate_invariant":True,"common_positive_affine_scale_factor":6},
            "reference_point_rank_reversal":{"points":[[1,3],[2,2]],"reference_4_4":[float(x) for x in first],"reference_4_10":[float(x) for x in second]},
            "igd_for_endpoint_approximation":{"reference_is_all_three_known_points":igd_to_true_finite,"reference_is_only_endpoints":igd_to_incomplete_reference},
            "limits":["Finite constructed decision set, not a continuous Pareto proof or solver benchmark","IGD reference here is known exactly only for this finite set","Positive affine scaling of every set and the same reference multiplies all HV values by a common factor"]}
    args.output_file.parent.mkdir(parents=True,exist_ok=True)
    args.output_file.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":"PASS","output":str(args.output_file)},ensure_ascii=False))


if __name__=="__main__": main()
