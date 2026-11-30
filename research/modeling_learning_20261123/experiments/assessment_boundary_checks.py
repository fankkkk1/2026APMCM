"""Finite constructed examples: PCA prediction, AHP consistency, TOPSIS context."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import numpy as np


def pca_example():
    # Four equiprobable points define the complete synthetic population.
    x=np.array([[10,.1],[10,-.1],[-10,.1],[-10,-.1]])
    y=np.array([1.,-1.,1.,-1.])
    centered=x-x.mean(axis=0)
    u,s,vt=np.linalg.svd(centered,full_matrices=False)
    scores=centered@vt[:1].T
    design=np.column_stack([np.ones(4),scores])
    beta=np.linalg.lstsq(design,y,rcond=None)[0]
    predicted=design@beta
    full_design=np.column_stack([np.ones(4),x])
    full=full_design@np.linalg.lstsq(full_design,y,rcond=None)[0]
    retained=float(s[0]**2/(s@s))
    reduced_mse=float(np.mean((predicted-y)**2))
    full_mse=float(np.mean((full-y)**2))
    assert retained>0.9999 and np.isclose(reduced_mse,1,atol=1e-14) and full_mse<1e-24
    return {"retained_variance_ratio":retained,"top_pc_linear_prediction_population_mse":reduced_mse,
            "both_features_population_mse":full_mse,"population_points":x.tolist(),"target":y.tolist(),
            "limit":"Complete finite population enumeration; no claim of holdout evaluation or PCA universally harming prediction"}


def ahp_example():
    vectors=[[F(99,100),F(1,200),F(1,200)],[F(1,10),F(2,5),F(1,2)]]
    output=[]
    for w in vectors:
        a=[[wi/wj for wj in w] for wi in w]
        aw=[sum((a[i][j]*w[j] for j in range(3)),F(0)) for i in range(3)]
        assert aw==[3*wi for wi in w] and sum(w)==1
        output.append({"weights":[float(v) for v in w],"a_times_w":[str(v) for v in aw],
                       "lambda_max_exact":3,"consistency_index_exact":0})
    return {"constructions":output,"proof":"A=w*(1/w)^T has rank one and positive eigenvalue trace(A)=3; A*w=3*w",
            "limit":"Zero internal consistency index cannot identify which preference weights are justified by the actual task"}


def topsis(values,weights):
    norms=np.linalg.norm(values,axis=0)
    if np.any(norms==0): raise ValueError("Zero column norm in this variant")
    scaled=values/norms*weights
    ideal=scaled.max(axis=0)
    anti_ideal=scaled.min(axis=0)
    plus=np.linalg.norm(scaled-ideal,axis=1)
    minus=np.linalg.norm(scaled-anti_ideal,axis=1)
    if np.any(plus+minus==0): raise ValueError("Undefined identical alternatives")
    return minus/(plus+minus)


def topsis_example():
    original=np.array([[5.,8.],[8.,5.]])
    dominated=np.array([5.,1.])
    weights=np.array([.51,.49])
    before=topsis(original,weights)
    after=topsis(np.vstack([original,dominated]),weights)
    assert all(np.all(p>=dominated) and np.any(p>dominated) for p in original)
    assert before[1]>before[0] and after[0]>after[1] and after[2]==0
    return {"definition":"all benefits, Euclidean column normalization, fixed weights, sample-based ideal and anti-ideal",
            "weights":weights.tolist(),"original_points":original.tolist(),"added_dominated_point":dominated.tolist(),
            "original_closeness":before.tolist(),"after_addition_closeness":after.tolist(),
            "limit":"This explicit vector-normalized variant; not a claim that every TOPSIS implementation uses these defaults"}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output-file",type=Path,required=True)
    args=p.parse_args()
    if args.output_file.exists(): raise FileExistsError(args.output_file)
    result={"not_competition_evidence":True,"status":"PASS","script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "pca":pca_example(),"ahp":ahp_example(),"topsis":topsis_example()}
    args.output_file.parent.mkdir(parents=True,exist_ok=True)
    args.output_file.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__": main()
