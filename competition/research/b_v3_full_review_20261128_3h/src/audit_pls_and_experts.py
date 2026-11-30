"""Finish saved-output arithmetic coverage for Table 5 and expert averaging."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2];OUT=HERE/'checks'
BASE=ROOT/'competition/logs/repro/b_full10_20261126'
index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
raw={}
for item in index:
    with np.load(ROOT/item['path']) as z:
        raw[item['heat']]={k:z[k] for k in ['co2_m3_s','co_m3_s']}

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def check(folder,keys,time_column,select=None):
    path=BASE/folder/'oof_predictions.csv';f=pd.read_csv(path)
    if select:f=f.query(select)
    rows=[];max_truth=0.
    for identity,z in f.groupby(['heat',*keys]):
        z=z.sort_values(time_column);t=z[time_column].to_numpy()
        assert not z[time_column].duplicated().any()
        heat=identity[0];state=dict(zip(keys,identity[1:]));ix=np.rint(t/.5).astype(int)
        for gas,prefix,array in [('CO2','co2','co2_m3_s'),('CO','co','co_m3_s')]:
            y=z[prefix+'_true'].to_numpy();p=np.maximum(z[prefix+'_pred_raw'].to_numpy(),0.)
            delta=float(np.max(abs(y-raw[heat][array][ix])));max_truth=max(max_truth,delta)
            assert delta<1e-12
            e=p-y
            rows.append(dict(heat=heat,gas=gas,**state,rmse=float(np.sqrt(np.mean(e*e))),
                mae=float(np.abs(e).mean()),r2=float(1-(e@e)/np.sum((y-y.mean())**2)),
                absolute_relative_volume_error=float(abs(np.trapezoid(e,t))/np.trapezoid(y,t))))
    detail=pd.DataFrame(rows);numeric=['rmse','mae','r2','absolute_relative_volume_error']
    macro=detail.groupby([*keys,'gas'])[numeric].mean().reset_index()
    saved=pd.read_csv(BASE/folder/'macro_metrics.csv');saved=saved[saved.evaluation=='full']
    if select:saved=saved.query(select)
    joined=macro.merge(saved,on=[*keys,'gas'],suffixes=('_new','_saved'),validate='one_to_one')
    assert len(joined)==len(macro)==len(saved)
    difference=max(float(abs(joined[k+'_new']-joined[k+'_saved']).max()) for k in numeric)
    assert difference<1e-9
    detail.to_csv(OUT/(folder+'_independent_per_heat.csv'),index=False)
    macro.to_csv(OUT/(folder+'_independent_macro.csv'),index=False)
    return dict(path=str(path.relative_to(ROOT)),sha256=sha(path),per_heat_groups=len(detail),
                macro_groups=len(macro),maximum_metric_difference=difference,max_raw_truth_difference=max_truth)

result=dict(status='PASS_SAVED_OUTPUT_RESCORING',predictive_models_refitted=0,
    PLS=check('clock_expanded_v2',['model'],'receipt_time_s'),
    experts=check('fusion_fixed_v1',['budget','strategy'],'target_time_s','budget == "fusion93_process2"'),
    scope='Current raw-label and arithmetic binding for existing PLS clock and 95-input expert comparisons, not new data, new model selection or physical delay identification.')
(OUT/'pls_and_expert_score_receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False))
