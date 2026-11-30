"""Describe frozen optical increments by observed cap/causal-context strata.

No threshold is tuned, no model is refitted, and no stratum is diagnosed as a
sensor fault. Point scores avoid integrating across disjoint selected samples.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[2]
PAPER=ROOT/'competition/paper/full10_third_draft_20261128'
OUT=HERE/'checks'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    pred=pd.read_csv(PAPER/'results/predictions.csv')
    pred=pred[(pred.protocol=='full')&pred.model.isin(['fusion','process'])]
    index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    frames=[];rows=[]
    for item in index:
        path=ROOT/item['path'];assert sha(path)==item['sha256']
        with np.load(path) as z:
            time=z['time_s'];volume=z['oxygen_m3'];fraction=np.mean(z['intensity']==65535,axis=1)
        broad=fraction>=.1
        last=np.maximum.accumulate(np.where(broad,np.arange(len(time)),-1))
        age=np.where(last>=0,(np.arange(len(time))-last)*.5,np.inf)
        cap=np.where(broad,'broad_ge10pct',np.where(fraction>0,'narrow_lt10pct','uncapped'))
        context=np.select([age<=4,age<=20,age<=60],['age_0_4s','age_4_20s','age_20_60s'],default='never_or_gt60s')
        progress=np.select([volume<500,volume<1500,volume<2500],['C_lt500','C_500_1500','C_1500_2500'],default='C_ge2500')
        feature=pd.DataFrame(dict(heat=item['heat'],time_s=time,cap_fraction=fraction,cap_stratum=cap,
                                  causal_broad_cap_context=context,oxygen_stratum=progress))
        frames.append(feature)
        z=pred[pred.heat==item['heat']].merge(feature,on=['heat','time_s'],validate='many_to_one')
        for dimension in ['cap_stratum','causal_broad_cap_context','oxygen_stratum']:
            for (gas,model,stratum),g in z.groupby(['gas','model',dimension]):
                e=g.prediction.to_numpy()-g.truth.to_numpy()
                rows.append(dict(heat=item['heat'],gas=gas,model=model,dimension=dimension,stratum=stratum,
                                 n=len(g),rmse=float(np.sqrt(np.mean(e*e))),signed_mean_error=float(e.mean())))
    all_frames=pd.concat(frames,ignore_index=True)
    f=pd.DataFrame(rows)
    per_heat=f.pivot(index=['heat','gas','dimension','stratum','n'],columns='model',values='rmse').reset_index()
    per_heat['fusion_minus_process']=per_heat.fusion-per_heat.process
    per_heat.to_csv(OUT/'optical_quality_paired_rmse_per_heat.csv',index=False)
    macro=per_heat.groupby(['gas','dimension','stratum']).agg(
        heat_count=('heat','nunique'),scored_frames=('n','sum'),
        process_macro_rmse=('process','mean'),fusion_macro_rmse=('fusion','mean'),
        mean_paired_rmse_change=('fusion_minus_process','mean')).reset_index()
    macro.to_csv(OUT/'optical_quality_paired_rmse_macro.csv',index=False)
    f.to_csv(OUT/'optical_quality_all_point_metrics.csv',index=False)
    all_frames.to_csv(OUT/'optical_quality_frame_states.csv',index=False)
    report=dict(status='COMPLETE_DESCRIPTIVE_RESCORING',created_utc=datetime.now(timezone.utc).isoformat(),
        source_sha256=sha(__file__),frozen_prediction_sha256=sha(PAPER/'results/predictions.csv'),
        total_native_frames=len(all_frames),broad_cap_frames=int((all_frames.cap_fraction>=.1).sum()),
        predeclared_states=dict(current_cap=['zero','positive below 0.1','at least 0.1'],
                               time_since_broad_cap_s=[4,20,60],
                               oxygen_cutpoints_m3=[500,1500,2500]),
        predictive_models_refitted=0,figures_drawn=0,
        limitations='Exploratory error localization on reused heats. Within a stratum the two predictors use identical targets; strata have different heat/time support and must not be compared as randomized interventions. Sparse broad-frame counts, process stage and flow/domain differences are confounded. No causal cap effect, fault diagnosis, threshold selection, algorithmic improvement or independent-test claim is made. No integration bridges disjoint stratum samples.')
    (OUT/'optical_quality_stratification_contract.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(macro.round(6).to_string(index=False))
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
