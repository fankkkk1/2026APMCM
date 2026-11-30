"""Recover an already-run flow-support guard from frozen branch outputs.

This is a developmental alternative, not a newly selected final predictor.
The old rule uses 0.8/1.2 source early-flow support and activates at t>=10 s.
"""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid

HERE=Path(__file__).resolve().parents[1];OUT=HERE/'checks'
p=pd.read_csv(OUT/'recovered_branch_predictions.csv')
p=p[p.family=='CL'].copy()
events=pd.read_csv(OUT/'onset_independent_events.csv')
q=events[events.threshold==1.].set_index('heat').q10.to_dict()
rows=[];flags=[]
for (heat,gas),z in p.groupby(['heat','gas']):
    z=z.sort_values('time_s');source=[value for name,value in q.items() if name!=heat]
    flag=q[heat]<.8*min(source) or q[heat]>1.2*max(source)
    gate=flag&(z.time_s.to_numpy()>=10.)
    truth=z.truth.to_numpy();t=z.time_s.to_numpy()
    prediction=np.where(gate,z.tree_recovered.to_numpy(),z.frozen_mixture.to_numpy())
    e=prediction-truth;a=cumulative_trapezoid(e,t,initial=0.)
    rows.append(dict(heat=heat,gas=gas,rmse=float(np.sqrt(np.mean(e*e))),
                     r2=float(1-(e@e)/np.sum((truth-truth.mean())**2)),
                     volume_error=float(abs(np.trapezoid(e,t))/np.trapezoid(truth,t)),
                     window30_rmse_m3=float(np.sqrt(np.mean((a[60:]-a[:-60])**2)))))
    if gas=='CO2':flags.append(dict(heat=heat,early_flow_m3_s=q[heat],
        source_min=min(source),source_max=max(source),flagged=bool(flag),gated_rows=int(gate.sum())))
f=pd.DataFrame(rows);m=f.groupby('gas')[['rmse','r2','volume_error','window30_rmse_m3']].mean().reset_index()
for gas,expected in [('CO2',1.96465),('CO',5.67391)]:
    assert abs(m[m.gas==gas].rmse.item()-expected)<1e-5
assert [r['heat'] for r in flags if r['flagged']]==['6C02057']
assert next(r for r in flags if r['flagged'])['gated_rows']==755
f.to_csv(OUT/'existing_flow_guard_per_heat.csv',index=False)
m.to_csv(OUT/'existing_flow_guard_macro.csv',index=False)
report=dict(status='PASS_EXISTING_RULE_FROZEN_RESCORING',flags=flags,
    predictive_models_refitted=0,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    old_rule_source='competition/research/b_paper_review_20261127/src/q3_process_templates.py',
    interpretation='Same previously explored rule, recovered from fixed outputs. Only A5 changes. First-10-s target flow is used only once origin t>=10 s; earlier outputs stay frozen. One flagged high-flow heat cannot validate general guard reliability or justify claiming a new independent optimum. Whole-heat CO volume error must remain visible.')
(OUT/'existing_flow_guard_contract.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print(m.round(6).to_string(index=False));print(f[f.heat=='6C02057'].round(6).to_string(index=False))
