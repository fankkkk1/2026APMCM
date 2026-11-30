"""Prepare fixed refinement figure inputs and pre-drawing evidence contracts.

No figure is drawn by Python. Run from the project root with its interpreter.
"""
import json
import hashlib
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
LOG=ROOT/'competition/logs/repro/b_refinement_20261126_1011'
OUT=ROOT/'competition/results/b_refinement_20261126'
PLOT=ROOT/'competition/src/b/plot_refinement_evidence.m'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    q1=pd.read_csv(LOG/'spectral_blocks_v2/per_heat_metrics.csv')
    q1=q1[(q1.protocol=='original_protocol')&(q1.scored=='all_observed')].copy()
    q1['attachment']=q1.heat.map({h:i+1 for i,h in enumerate(sorted(q1.heat.unique()))})
    assert len(q1)==60 and q1.relative_l2.notna().all()
    q1.to_csv(OUT/'Q1_blocks.csv',index=False)
    q2=pd.read_csv(LOG/'onset_local_v1/onset_macro.csv')
    q2=q2[q2.origin_s==10.].copy()
    assert len(q2)==15
    q2.to_csv(OUT/'Q2_onset.csv',index=False)
    local=pd.read_csv(LOG/'onset_local_v1/local_profile_summary.csv')
    a=local[local.trend_degree==1][['heat','gas','best_tau_s']].rename(columns={'best_tau_s':'linear_trend_tau_s'})
    b=local[local.trend_degree==2][['heat','gas','best_tau_s']].rename(columns={'best_tau_s':'quadratic_trend_tau_s'})
    both=a.merge(b,on=['heat','gas'],validate='one_to_one')
    assert len(both)==18
    both.to_csv(OUT/'Q2_local_sensitivity.csv',index=False)
    q3=pd.read_csv(LOG/'common_horizon_v1/macro_metrics.csv')
    q3=q3[q3.evaluation=='full'].copy()
    assert len(q3)==48 and q3.n.eq(11030).all()
    base=q3[q3.budget=='training_mean']
    assert base.groupby('gas').rmse.nunique().eq(1).all()
    q3.to_csv(OUT/'Q3_horizons.csv',index=False)
    descriptions=[
      ('B_REF_Q1',['Q1'],'Do local interpolation and a bounded log-rank8 reconstruction differ on the same hidden blocks?',
       'Linear interpolation is a strong conservative baseline; differences depend on axis and metric.',
       [('a','Time-block relative L2 errors for each of ten heats.'),('b','Wavelength-block relative L2 errors for the same heats.')],
       ['Q1_blocks.csv'],['spectral_blocks_v2/per_heat_metrics.csv','spectral_blocks_v2/fit_diagnostics.json'],
       'Paired block-reconstruction errors. Each point is the within-heat average over the original protocol cases, and all observed hidden values are scored, including recorded caps. Small horizontal offsets separate the three methods within each attachment; there is no implied continuity across heats. No error bars are shown. Log-rank8 is the explicitly defined 20-iteration prototype; 91 of all 150 original-plus-external fits did not reach its tolerance. True values above saturation are unknown.',
       ['Reconstruction of recorded observations is not recovery of a noise-free spectrum.','Relative L2 and RMSE need not rank methods identically.'],90),
      ('B_REF_Q2',['Q2'],'Does the early progress rule predict onset, and are local dynamic delays stable?',
       'The fixed-origin progress rule improves onset MAE, while fitted local delays depend on the trend model.',
       [('a','Nine-heat leave-one-out onset MAE using only the first 10 s of oxygen to estimate early flow.'),('b','Local diagnostic delay under linear versus quadratic trend, for each heat and gas.')],
       ['Q2_onset.csv','Q2_local_sensitivity.csv'],['onset_local_v1/onset_macro.csv','onset_local_v1/local_profile_summary.csv'],
       'Onset prediction and local dynamic sensitivity. (a) Equal-heat absolute timing error, with onset defined by the first raw CO2 reading at or above each threshold. Early flow is estimated from raw cumulative oxygen at 0–10 s. (b) Local fitted delays for the same 100–220 s receiver window; the diagonal denotes identical estimates. There are nine heats per gas. The grid and 5% near-minimum set are descriptive, not confidence intervals. Neither panel independently measures pure transport delay.',
       ['Only one heat has the high-flow regime.','Local estimates are in-sample diagnostics with unknown reaction and instrument contributions.'],100),
      ('B_REF_Q3',['Q3'],'How does fixed-horizon error change when every horizon uses identical receiver targets?',
       'Pure optical errors fall over much of 0–60 s without an isolated 20 s optimum; this does not identify transport delay.',
       [('a','CO2 macro RMSE across horizons.'),('b','CO macro RMSE across the same horizons and target support.')],
       ['Q3_horizons.csv'],['common_horizon_v1/macro_metrics.csv','common_horizon_v1/run.json'],
       'Fixed-horizon developmental prediction on common receiver support. The same 11,030 raw target records from nine heats are used at every horizon. Curves are equal-heat mean RMSE, not pooled-row RMSE. Feature-filter constants were selected using H=0 training groups and frozen across horizons; regression maps were refitted for each horizon. The training-mean baseline is exactly unchanged. The process curve uses 16 causal process features; the stronger cumulative-oxygen-only H=0 baseline is reported separately. These curves do not estimate a physical delay.',
       ['Repeated development on nine heats limits final generalization claims.','The 54-dimensional feature bank here differs from the separate fixed 93-dimensional comparison.'],100)
    ]
    for fid,questions,question,claim,panels,inputs,sources,caption,limits,height in descriptions:
        rec=json.loads((ROOT/'competition/logs/repro/figure.template.json').read_text(encoding='utf8'))
        rec.update(record_type='figure_record',figure_id=fid,question_ids=questions,figure_kind='developmental result comparison',research_question=question,supported_claim=claim)
        rec['panels']=[dict(panel_id=p,evidence_role='comparison' if p=='a' else 'sensitivity',evidence_description=d,source_ids=[f's{i+1}' for i in range(len(sources))],transformation_ids=['fixed_table_selection']) for p,d in panels]
        rec['sources']=[dict(source_id=f's{i+1}',path=str((LOG/s).relative_to(ROOT)).replace('\\','/'),sha256=sha(LOG/s),source_reference='Saved real-data developmental experiment',variables_and_units={'definition':'See source column names; time s, flow m3/s, relative L2 dimensionless'}) for i,s in enumerate(sources)]
        rec['transformations']=[dict(step_id='fixed_table_selection',inputs=sources,script=str(Path(__file__).relative_to(ROOT)).replace('\\','/'),script_sha256=sha(Path(__file__)),run_record='competition/logs/repro/b_refinement_20261126_1011/figure_input_preparation.json',parameters={'aggregation':'Existing per-heat or macro values, no new statistical intervals'},random_seed=None,exclusions_and_counts='Filters and exact expected row counts asserted in source',output_path=[str((OUT/x).relative_to(ROOT)).replace('\\','/') for x in inputs],output_sha256=[sha(OUT/x) for x in inputs])]
        rec['plotting'].update(script=str(PLOT.relative_to(ROOT)).replace('\\','/'),script_sha256=sha(PLOT),inputs=[str((OUT/x).relative_to(ROOT)).replace('\\','/') for x in inputs],target_width_mm=180,target_height_mm=height,font_names=['Arial'],minimum_font_size_pt=8)
        rec['caption'].update(text=caption,uncertainty_definition='None; no confidence or prediction intervals drawn',sample_size_and_replication_unit='Ten heats for Q1; nine labeled heats for Q2/Q3. Sampling rows are not independent heats.',statistical_method='Descriptive fixed-protocol developmental comparison')
        rec['manuscript_claims']=[{'location':'题目分析报告.md corresponding question','claim':claim}]
        rec['conditions_and_limitations']=limits
        rec['unresolved_issues']=['Formal paper embedding has not been performed.']
        (ROOT/f'competition/logs/repro/{fid}.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf8')
    (LOG/'figure_input_preparation.json').write_text(json.dumps({'status':'complete','figures':3,'plotting_backend':'MATLAB only','inputs':[{'path':str(p.relative_to(ROOT)),'sha256':sha(p)} for p in OUT.glob('Q*.csv')]},indent=2),encoding='utf8')


if __name__=='__main__':prepare()
