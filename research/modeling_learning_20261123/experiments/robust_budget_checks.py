"""Exact synthetic budget-uncertainty example; not competition evidence."""
from __future__ import annotations
import argparse
import datetime as dt
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path


def budget_vertices(n, gamma):
    """Vertices of [0,1]^n intersect sum(u)<=gamma, by exact enumeration."""
    points=set()
    for binary in product((F(0),F(1)), repeat=n):
        if sum(binary)<=gamma:points.add(binary)
        for k in range(n):
            rest=sum(binary[j] for j in range(n) if j!=k)
            remaining=gamma-rest
            if 0<=remaining<=1:
                point=list(binary);point[k]=remaining;points.add(tuple(point))
    return sorted(points)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=False)
    deviations=(F(4),F(2),F(1))
    nominal=F(10);capacity=F(15)
    cases=[]
    for gamma in (F(0),F(1),F(3,2),F(3)):
        vertices=budget_vertices(3,gamma)
        values=[sum(d*u for d,u in zip(deviations,v)) for v in vertices]
        support=max(values)
        # Independent LP-dual breakpoint evaluation: Gamma*z+sum(max(d-z,0)).
        dual=min(gamma*z+sum(max(d-z,F(0)) for d in deviations)
                 for z in (F(0),*deviations))
        assert support==dual
        # max t subject to t>=0 and all uncertain row loads <=capacity.
        t=capacity/(nominal+support)
        assert all((nominal+v)*t<=capacity for v in values)
        assert (nominal+support)*t==capacity
        signed=[]
        for signs in product((-1,1),repeat=3):
            load=t*(nominal+sum(d*s for d,s in zip(deviations,signs)))
            signed.append({'signs':list(signs),'load':str(load),'violates':load>capacity})
        violation_probability=F(sum(r['violates'] for r in signed),len(signed))
        cases.append({'gamma':str(gamma),'support_primal':str(support),
                      'support_dual':str(dual),'vertex_count':len(vertices),
                      'maximizer':[str(x) for x in vertices[values.index(support)]],
                      'optimal_t':str(t),'max_load_in_budget_set':str((nominal+support)*t),
                      'max_load_in_full_box':str((nominal+sum(deviations))*t),
                      'independent_symmetric_sign_violation_probability':str(violation_probability),
                      'sign_outcomes':signed})
    assert [r['support_primal'] for r in cases]==['0','4','5','7']
    assert [r['optimal_t'] for r in cases]==['3/2','15/14','1','15/17']
    assert [r['independent_symmetric_sign_violation_probability'] for r in cases]==['1/2','1/4','1/8','0']
    result={'status':'PASS','not_competition_evidence':True,
            'created_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
            'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'arithmetic':'Exact rational arithmetic; no sampled probabilities or solver tolerance',
            'model':{'decision':'nonnegative dimensionless t','capacity_units':15,
                     'load_units':'t*(10+4*u1+2*u2+u3)',
                     'budget_set':'-1<=u_j<=1, sum(abs(u_j))<=Gamma',
                     'probability_example':'independent equiprobable signs +/-1; not a calibrated data model'},
            'cases':cases,
            'limits':['Support enumeration uses a nonnegative coefficient row; general signed decisions require absolute-value handling',
                      'Budget-feasibility guarantee is conditional on membership in the chosen set',
                      'Gamma is not a confidence level or a generally calibrated violation probability',
                      'No claim to reproduce the paper numerical applications or general probability bounds']}
    out=args.output_dir/'results.json'
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'cases':[{k:r[k] for k in ['gamma','support_primal','optimal_t','independent_symmetric_sign_violation_probability']} for r in cases]}))


if __name__=='__main__':main()
