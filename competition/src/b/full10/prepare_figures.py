"""Prepare native MATLAB figure inputs and per-panel evidence contracts."""
from pathlib import Path
import json,shutil,argparse
import numpy as np,pandas as pd
from scipy.io import savemat
from refinement_common import ROOT,LOG,load_heats,save,digest

OUT=ROOT/'competition/results/b_full10_20261126';DATA=OUT/'figure_inputs';FIG=ROOT/'competition/figures/b_full10_20261126'
PLOT=ROOT/'competition/src/b/full10/plot_full10.m'

def contract(fid,q,kind,question,panels,inputs,height):
 r=json.loads((ROOT/'competition/logs/repro/figure.template.json').read_text(encoding='utf8'))
 r.update(record_type='figure_record',figure_id='B10_'+fid,question_ids=q,figure_kind=kind,research_question=question,supported_claim='Descriptive evidence with conditions in final report')
 r['sources']=[dict(source_id='s'+str(i),path=x.relative_to(ROOT).as_posix(),sha256=digest(x),source_reference='Current full-ten-heat study or gas-independent inherited experiment',variables_and_units={'time':'s','wavelength':'nm','flow':'m3/s','volume':'m3'}) for i,x in enumerate(inputs,1)]
 r['panels']=[dict(panel_id=chr(97+i),evidence_role=role,evidence_description=desc,source_ids=['s'+str(j+1) for j in range(len(inputs))],transformation_ids=['prepare']) for i,(role,desc) in enumerate(panels)]
 r['transformations']=[dict(step_id='prepare',script=Path(__file__).relative_to(ROOT).as_posix(),script_sha256=digest(__file__),parameters={'current_heat_count':10,'no_final_test_claim':True},run_record='competition/logs/repro/b_full10_20261126/figure_inputs.json')]
 r['plotting'].update(script=PLOT.relative_to(ROOT).as_posix(),script_sha256=digest(PLOT) if PLOT.exists() else None,inputs=[x.relative_to(ROOT).as_posix() for x in inputs],target_width_mm=160,target_height_mm=height,font_names=['Arial'],minimum_font_size_pt=7.5)
 r['caption'].update(text='Bind to actual detailed-report caption after export',uncertainty_definition='No confidence intervals; thresholds and model comparisons are descriptive',sample_size_and_replication_unit='Ten heats; time rows are not independent heat replications')
 r['conditions_and_limitations']=['Q1 input fields identical to preceding checked data','Gas units follow problem statement m3/s','Time alignment does not identify a unique pure transport delay']
 (ROOT/f'competition/logs/repro/B10_{fid}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')

def prepare_base():
 DATA.mkdir(parents=True,exist_ok=True);FIG.mkdir(parents=True,exist_ok=True)
 heats=load_heats();b=heats[0];c=heats[5]
 arrays=dict(wB=b['wavelength_nm'],medianB=np.median(b['intensity'],axis=0),wC=c['wavelength_nm'],medianC=np.median(c['intensity'],axis=0),cap_fraction_C=np.mean(c['intensity']==65535,axis=0))
 audit=ROOT/'competition/paper/first_draft_20261126/figure_inputs/spectral_repair_audit.csv';a=pd.read_csv(audit);r=a[a.heat==b['heat']].iloc[np.abs(a[a.heat==b['heat']].robust_z).argmax()]
 i=int(r.Sequence)-1;j=int(r.channel_1based)-1;lo=max(0,i-4);hi=min(len(b['time_s']),i+5)
 with np.load(ROOT/f'competition/paper/first_draft_20261126/figure_inputs/cleaned_{b["heat"]}.npz') as z:
  arrays.update(repair_t=b['time_s'][lo:hi],repair_raw=b['intensity'][lo:hi,j],repair_clean=z['intensity'][lo:hi,j],repair_time=b['time_s'][i],repair_wave=b['wavelength_nm'][j])
 savemat(DATA/'spectral_examples.mat',arrays,do_compression=True)
 q1=pd.read_csv(ROOT/'competition/paper/first_draft_20261126/figure_inputs/heat_summary.csv');q1.to_csv(DATA/'heat_summary.csv',index=False)
 source=ROOT/'competition/logs/repro/b_refinement_20261126_1011/spectral_blocks_v2/per_heat_metrics.csv';d=pd.read_csv(source);d=d[(d.protocol=='original_protocol')&(d.scored=='all_observed')];d['attachment']=d.heat.map({h['heat']:h['attachment'] for h in heats});d.to_csv(DATA/'q1_blocks.csv',index=False)
 oxygen=pd.read_csv(LOG/'oxygen_replay_v1/diagnostics.csv');domain=[]
 for h in heats:
  row=oxygen[oxygen.heat==h['heat']].iloc[0];domain.append(dict(attachment=h['attachment'],heat=h['heat'],mean_q_m3_s=row.q_mean_m3_s,mean_log_brightness=float(np.log1p(h['intensity'].mean(axis=1)).mean()),cap_fraction=float(np.mean(h['intensity']==65535))))
 pd.DataFrame(domain).to_csv(DATA/'domains.csv',index=False)
 o=pd.read_csv(LOG/'onset_local_v1/onset_macro.csv');o[o.origin_s==10].to_csv(DATA/'q2_onset.csv',index=False)
 local=pd.read_csv(LOG/'onset_local_v1/local_profile_summary.csv');aa=local[local.trend_degree==1][['heat','gas','best_tau_s']].rename(columns={'best_tau_s':'linear_tau_s'});bb=local[local.trend_degree==2][['heat','gas','best_tau_s']].rename(columns={'best_tau_s':'quadratic_tau_s'});aa.merge(bb,on=['heat','gas'],validate='one_to_one').to_csv(DATA/'q2_local_delay.csv',index=False)
 # These exact ten Q1 surfaces were already drawn/exported in MATLAB. No gas fields enter them.
 for group in [1,2]:
  stem=ROOT/f'competition/figures/first_draft_20261126/Q1_surfaces_{group}';target=FIG/f'result_q1_surfaces_{group}'
  for ext in ['png','svg','pdf','fig']:shutil.copy2(stem.with_suffix('.'+ext),target.with_suffix('.'+ext))
  (FIG/'_qa').mkdir(exist_ok=True);shutil.copy2(stem.parent/'_qa'/(stem.name+'_grayscale.png'),FIG/'_qa'/(target.name+'_grayscale.png'))
  contract(target.name,['Q1'],'result','What are the ten continuous native-grid surfaces?', [('heat reconstruction',f'Attachment {(group-1)*5+i+1}') for i in range(5)],[ROOT/'competition/paper/first_draft_20261126/figure_inputs/surfaces.mat'],150)
 specs=[
 ('raw_q1_native',['Q1'],'raw','How do spectra and capped wavelengths vary?', [('native coordinates','Median spectra in two native grids'),('recorded cap','Fraction capped at each native wavelength for heat6')],[DATA/'spectral_examples.mat'],90),
 ('process_q1_repair',['Q1'],'process','Which isolated points were changed?', [('local repair','Largest flagged standardized candidate in heat1'),('audit magnitude','Per-heat candidate replacement percentage')],[DATA/'spectral_examples.mat',DATA/'heat_summary.csv',audit],90),
 ('result_q1_blocks',['Q1'],'result','How large are held-block errors?', [('time gaps','Matched missing time blocks'),('wavelength gaps','Matched missing wavelength blocks')],[DATA/'q1_blocks.csv'],90),
 ('raw_q2_signals',['Q2'],'raw','What simultaneous changes require a quality scenario?', [('counter','Raw counter change around A5tail'),('gas','Raw CO2 and CO around A5tail')],[LOG/'gas_offline_v1/offline_signals.csv'],90),
 ('process_q2_delay',['Q2'],'process','Does inverse-flow onset forecasting help and is pure delay stable?', [('onset validation','Ten-heat fixed10s prediction'),('identifiability','Linear versus quadratic local delay fits')],[DATA/'q2_onset.csv',DATA/'q2_local_delay.csv'],100),
 ('result_q2_relations',['Q2'],'result','How do gas flows and integrals vary with supply?', [('flow relationship','CO2 versus oxygen'),('flow relationship','CO versus oxygen'),('cumulative relationship','CO2 integral versus oxygen'),('cumulative relationship','CO integral versus oxygen')],[LOG/'gas_offline_v1/offline_signals.csv'],126),
 ('raw_q3_domains',['Q3'],'raw','How much do the input domains differ across heats?', [('process shift','Mean oxygen flow by heat'),('optical shift','Mean log spectral brightness by heat')],[DATA/'domains.csv'],90)]
 for spec in specs:contract(*spec)
 for h in heats:contract('result_q2_six_'+h['heat'],['Q2'],'result','Six continuous curves for '+h['heat'],list(zip(['supply flow','supply integral','gas flow','gas flow','gas integral','gas integral'],['q','C','CO2','CO','G_CO2','G_CO'])),[LOG/'gas_offline_v1/offline_signals.csv'],125)
 save(LOG/'figure_inputs.json',dict(status='base_prepared',script_sha256=digest(__file__),heats=10,variables='Time s, wavelength nm, flow m3/s, volume m3; matrices time by wavelength'))

def prepare_final():
 d=pd.read_csv(LOG/'causal_coarse_v1/oof_predictions.csv');p=d[(d.family=='HGB')&(d.horizon_s==0)&(d.training_policy=='full')&(d.budget.isin(['oxygen','optical','fusion']))].copy();assert len(p)==3*13589
 p.to_csv(DATA/'q3_primary_oof.csv',index=False)
 d=pd.read_csv(LOG/'fusion_fixed_v1/macro_metrics.csv');d[(d.budget=='fusion93_process2')&(d.evaluation=='full')].to_csv(DATA/'q3_combinations.csv',index=False)
 d=pd.read_csv(LOG/'common_horizon_v2/macro_metrics.csv');d=d[d.evaluation=='full'];assert d.n.eq(12389).all();d.to_csv(DATA/'q3_horizons.csv',index=False)
 for fid,question,panels,files,height in [
 ('process_q3_combinations','How do pooled training and nine experts compare?', [('CO2 error','Macro CO2 RMSE and explicit rounds'),('CO error','Macro CO RMSE and explicit rounds')],['q3_combinations.csv'],100),
 ('result_q3_horizons','How does error change at fixed receiving targets?', [('CO2 forecast','H0–60 on12389common targets'),('CO forecast','Same receiving target support')],['q3_horizons.csv'],100)]:contract(fid,['Q3'],'process' if fid.startswith('process') else 'result',question,panels,[DATA/f for f in files],height)
 for heat in sorted(p.heat.unique()):contract('result_q3_oof_'+heat,['Q3'],'result','What are genuinely held-out predictions on '+heat,[('CO2 validation','Rawtruth and three input budgets'),('CO validation','Rawtruth and three input budgets')],[DATA/'q3_primary_oof.csv'],90)
 contract('flow_overall_model',['Q1','Q2','Q3'],'method','How do the three tasks share data and validation?', [('architecture','Ten labeled heats; offline and online paths')],[LOG/'model_contract.md'],90)
 save(LOG/'figure_inputs.json',dict(status='PASS',script_sha256=digest(__file__),heats=10,all_q3_horizon_targets=12389,primary_oof_rows=len(p)))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['base','final']);a=p.parse_args()
 if a.phase=='base':prepare_base()
 else:prepare_final()
