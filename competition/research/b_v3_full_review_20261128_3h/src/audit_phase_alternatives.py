"""Check alternative explanations for the new descriptive progress strata.

Only frozen outputs are scored. The same thresholds and both full/tail-omitted
supports are retained. No phase-gated predictor is fitted or selected here.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1]
OUT=HERE/'checks'
q=pd.read_csv(OUT/'optical_quality_frame_states.csv')
p=pd.read_csv(OUT/'recovered_branch_predictions.csv')
f=p.merge(q[['heat','time_s','oxygen_stratum']],on=['heat','time_s'],validate='many_to_one')
cutoffs={'6C02057':376.,'6C02059':717.5}
f['tail_keep']=f.time_s < f.heat.map(cutoffs).fillna(np.inf)
rows=[]
for support,frame in [('complete',f),('tails_omitted_scoring_only',f[f.tail_keep])]:
    for keys,z in frame.groupby(['heat','family','gas','oxygen_stratum']):
        for branch,column in [('tree','tree_recovered'),('reference','reference'),('mixture','frozen_mixture')]:
            error=z[column].to_numpy()-z.truth.to_numpy()
            rows.append(dict(support=support,heat=keys[0],family=keys[1],gas=keys[2],
                             oxygen_stratum=keys[3],branch=branch,n=len(z),
                             rmse=float(np.sqrt(np.mean(error*error))),bias=float(error.mean())))
r=pd.DataFrame(rows)
r.to_csv(OUT/'phase_component_metrics_per_heat.csv',index=False)
m=r.groupby(['support','family','gas','oxygen_stratum','branch']).agg(
    heat_count=('heat','nunique'),scored_frames=('n','sum'),rmse=('rmse','mean'),bias=('bias','mean')).reset_index()
m.to_csv(OUT/'phase_component_metrics_macro.csv',index=False)
comparison=r[r.branch=='mixture'].pivot(index=['support','heat','gas','oxygen_stratum','n'],columns='family',values='rmse').reset_index()
comparison['delta_optical_minus_process']=comparison.CL-comparison.C
comparison.to_csv(OUT/'phase_paired_sensitivity.csv',index=False)
summary=comparison.groupby(['support','gas','oxygen_stratum']).agg(
    heats=('heat','nunique'),frames=('n','sum'),process=('C','mean'),optical=('CL','mean'),
    delta=('delta_optical_minus_process','mean'),improving_heats=('delta_optical_minus_process',lambda x:int((x<0).sum()))).reset_index()
summary.to_csv(OUT/'phase_paired_sensitivity_macro.csv',index=False)
contract=dict(status='COMPLETE_FROZEN_OUTPUT_DIAGNOSTIC',predictive_models_refitted=0,
    thresholds_m3=[500,1500,2500],tail_cutoffs_s=cutoffs,
    actual_interpretation='The process-stage pattern is localized on the same repeatedly used heats, and tail exclusion changes scoring only. It can guide a later source-only nested phase/gating study. It cannot justify choosing a phase cutoff/weight from the held-heat errors, diagnose a cap/tail cause, or establish future-heat endpoint accuracy.')
(OUT/'phase_alternative_contract.json').write_text(json.dumps(contract,ensure_ascii=False,indent=2),encoding='utf8')
print(summary.round(6).to_string(index=False))
