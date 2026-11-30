"""Compare isolated final replays with the retained accepted experiment outputs."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def tables(a,b):
    x=pd.read_csv(a);y=pd.read_csv(b)
    assert list(x.columns)==list(y.columns) and x.shape==y.shape
    maxima={}
    for col in x:
        if pd.api.types.is_numeric_dtype(x[col]):
            u=x[col].to_numpy(float);v=y[col].to_numpy(float)
            assert np.array_equal(np.isnan(u),np.isnan(v))
            assert np.allclose(u,v,rtol=1e-9,atol=1e-8,equal_nan=True),(a,col)
            maxima[col]=float(np.max(np.abs(u-v),initial=0,where=np.isfinite(u-v)))
        else:assert x[col].fillna('').equals(y[col].fillna('')),(a,col)
    return dict(reference=a.relative_to(ROOT).as_posix(),reference_sha256=sha(a),
        replay=b.relative_to(ROOT).as_posix(),replay_sha256=sha(b),rows=len(x),max_absolute_differences=maxima)

def compare_json(x,y,path=''):
    if isinstance(x,dict):
        assert x.keys()==y.keys(),path
        for k in x:compare_json(x[k],y[k],path+'/'+str(k))
    elif isinstance(x,list):
        assert len(x)==len(y),path
        for i,(u,v) in enumerate(zip(x,y)):compare_json(u,v,path+'/'+str(i))
    elif isinstance(x,(float,int)) and not isinstance(x,bool):
        assert np.isclose(x,y,rtol=1e-9,atol=1e-8,equal_nan=True),(path,x,y)
    else:assert x==y,(path,x,y)

def main():
    reports=[];arrays=[]
    specs=[(ROOT/'competition/research/b_deep5h_20261126/results/lowrank_blocks_v1',
        HERE/'runs/spectral_validation_full',['block_metrics.csv','by_heat.csv','macro_metrics.csv']),
        (ROOT/'competition/logs/repro/b_refinement_20261126_1011/counter_nested_v1',
        HERE/'runs/counter_validation_full',['outer_block_metrics.csv','inner_selection.csv','per_heat_metrics.csv','macro_metrics.csv'])]
    for old,new,names in specs:
        for name in names:reports.append(tables(old/name,new/name))
    old,new,_=specs[0]
    a=old/'choices.json';b=new/'choices.json'
    compare_json(json.loads(a.read_text(encoding='utf8')),json.loads(b.read_text(encoding='utf8')))
    for p in sorted(new.glob('*_predictions.npz')):
        ref=old/p.name
        with np.load(ref) as x,np.load(p) as y:
            assert x.files==y.files
            diff=0.
            for key in x.files:
                assert x[key].shape==y[key].shape
                assert np.allclose(x[key],y[key],rtol=1e-9,atol=1e-8,equal_nan=True),(p,key)
                diff=max(diff,float(np.max(np.abs(x[key]-y[key]),initial=0)))
            arrays.append(dict(replay=p.relative_to(ROOT).as_posix(),reference_sha256=sha(ref),
                replay_sha256=sha(p),array_count=len(x.files),max_absolute_difference=diff))
    assert len(arrays)==40
    result=dict(status='PASS',entry_sha256=sha(__file__),tables=reports,selected_rank_and_inner_support_match=True,
        choices_reference_sha256=sha(a),choices_replay_sha256=sha(b),prediction_array_files=arrays,
        relative_tolerance=1e-9,absolute_tolerance=1e-8,
        scope='Numerical reproduction of retained outputs, not new independent validation data.')
    target=HERE/'evidence/final_replay_comparison.json'
    target.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(dict(status='PASS',tables=len(reports),prediction_files=len(arrays),
        maximum_prediction_difference=max(x['max_absolute_difference'] for x in arrays))))

if __name__=='__main__':main()
