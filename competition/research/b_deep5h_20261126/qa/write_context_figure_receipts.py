"""Bind independent context pass and initial standalone14-figure review."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2]
def rec(p):
 p=Path(p);return dict(path=str(p.relative_to(ROOT)).replace('\\','/'),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def save(n,x):
 p=Q/n;assert not p.exists();p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(rec(p)),flush=True)
now=datetime.now(timezone.utc).isoformat()
directory=Q/'domain_context_numeric_v2';c=json.loads((directory/'checks.json').read_text(encoding='utf8'))
inputs=json.loads((directory/'input_hashes.json').read_text(encoding='utf8'))
drift=[rel for rel,h in inputs.items()if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=h]
clarification_addendum=None
if drift:
 assert len(drift)==1 and drift[0].endswith('机理与评价口径澄清.md'),drift
 p=ROOT/drift[0];text=p.read_text(encoding='utf8')
 old=text.replace('在对应的连续严格增加区间，定义同一累计时钟的导数$q^a=dC^a/dt$，它等价于','在连续严格增加区间，它等价于')
 old=old.replace(r'\int_{u(v)}^{v-\tau_0}q^a(s)\,ds=k.',r'\int_{u(v)}^{v-\tau_0}q(s)\,ds=k.')
 old=old.replace('这里的$q^a$不能由另一条离线平滑累计曲线的流率任意替代。仅在该区间可近似认为$q^a(s)=q$恒定时，才退化为','仅在该输运区间可近似认为$q(s)=q$恒定时，才退化为')
 assert hashlib.sha256(old.encode('utf8')).hexdigest()==inputs[drift[0]],'Other clarification changes require review'
 clarification_addendum=dict(current_file=rec(p),original_hash=inputs[drift[0]],
  actual_change='Section4explicitlydefinesqa=dCa/dtandusesitintheprogressintegral,excludingarbitrarysmoothingreplacement.',
  difference_reversal_matches_original_hash=True,status='PASS_CONDITIONAL')
save('P2_context_numeric.json',dict(schema_version=1,record_type='independent_P2_measurement_and_inherited_context_component',
 status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',reviewer_task='/root/b_m1_review',reviewed_at_utc=now,
 checks=rec(directory/'checks.json'),bound_input_manifest=rec(directory/'input_hashes.json'),bound_input_files=len(inputs),
 independent_script=rec(Q/'check_domain_context.py'),actual_exit_code=0,actual_seconds=c['seconds'],
 postreview_clarification_addendum=clarification_addendum,
 severity_counts=dict(P0=0,P1=0,P2=0),scope=c['scope'],confirmed_measurement=c['measurement'],
 confirmed_onset=c['onset'],confirmed_inherited=c['inherited'],conditional_derivations=c['conditional_derivations'],
 interpretation_note='For the progress integral identity, q must be the derivative of the same cumulative curve Ca. A separately smoothed-q model cannot silently substitute into a raw-counter clock. This is a clarification of conditions, not evidence of numerical failure.',
 qa_rework_history=[dict(directory='qa/domain_context_numeric_v1',issue='QA initially treated the top-level heat index list as a dictionary.',
 resolution='Read-only index access corrected; independent v2 numerical replay passed. No author source/results changed.')],
 not_reviewed=['D full outcomes','Final report/paper','Figure embedding','OverallP2']))

d=Q/'figure_component_v1';values=json.loads((d/'value_checks.json').read_text(encoding='utf8'));meta=json.loads((d/'file_metadata.json').read_text(encoding='utf8'))
notes={
 'raw_q1_coherent_change':'Recorded flare reference/local median and UV/NIR context; not clean truth or identified physical/instrument cause. Panelb north-west legend touches the NIR rise near0s and needs one local relocation.',
 'raw_q3_band_boundaries':'Heat-normalized median profiles and exact numerical bin boundaries; not a calibrated wavelength correction or hardware identification.',
 'result_q1_gap_scale':'Ten heat-level means and all per-heat observations for held recorded blocks; shapes distinguish linear/PCHIP; not clean latent truth.',
 'raw_q2_tail_events':'Both gas drops and counter/brightness context retained; brightness responses differ. No common failure cause inferred. A7counter spike reaches auto-axis upper limit but numerical value is retained and visible.',
 'process_q2_regularization':'Nine-setting min/max envelope is deterministic parameter sensitivity; frozen reference is a model curve, not measured flow or confidence interval.',
 'process_q3_residual_change':'Paired same-target per-heat changes and0reference; mixed/unfavorable heats retained; no claim all heats improve.',
 'result_q3_information_blocks':'Each gas normalized to its own same-support oxygen macroRMSE; circle/square redundancy; dimensionality is not predictive information.',
 'result_q3_cross_domain':'Each transfer ratio uses its own domain oxygen baseline;4-to6versus6-to4budgets differ; no hardware causal conclusion.',
 'process_q1_gain_stress':'Original-recorded-reference perturbation stress; mean of casewise ratios, commonAeval, no clean-noise/false-positive interpretation. Both heatmaps numerical labels checked.',
 'result_q1_lowrank_blocks':'Ten heat means and all observations; identical blocks, relativeL2and absoluteRMSE retained. Nested projection does not dominate uniformly; r is projection dimension.',
 'result_q2_curvature_limits':'All24candidate settings for each displayed heat; eta dimensionless; native0.5sgrid peak, not exact continuous supremum or true instantaneous flow.',
 'process_q3_representation_controls':'Optical denominatorbase93; fusion denominatoroxygen; each gas/same receiver support; selected and fixed developmental controls distinguished.',
 'result_q3_axis_jitter':'Trainingdelta0and hypothetical test-axis shifts; relative nominal macroRMSE; axis spans disclose percentage-size effects, not physical calibration.',
 'flow_overall_model':'Three parallel offlineQ1/Q2and causal-prefixQ3branches. Fifteen directed native annotation arrows visually checked; no Q1centeredrepair-to-Q3online path.14textnodes and zero unused axes confirmed.'}
rows=[]
for m in meta:
 name=m['figure'];rows.append(dict(figure_id=name,data_consistency='PASS',standalone_color='PASS',standalone_grayscale='PASS',
 final_width_pdf150_review='MINOR_FIX_REQUIRED'if name=='raw_q1_coherent_change'else'PASS',
 actual_pdf_width_mm=m['width_mm'],actual_pdf_height_mm=m['height_mm'],actual_pdf_font_sizes_pt=m['pdf_font_sizes_pt'],
 scientific_scope=notes[name],manuscript_embedding='NOT_REVIEWED',final_caption_claim_alignment='PENDING_FINAL_REPORT'))
save('P2_figures_standalone_round1.json',dict(schema_version=1,record_type='independent_P2_standalone_figure_component_round1',
 status='MINOR_FIX_REQUIRED',overall_P2_status='NOT_SIGNED',reviewer_task='/root/b_m1_review',reviewed_at_utc=now,
 scope='Thirteen existing MATLAB data figures plus overallflow; no pending clock figure or manuscript embedding accepted.',
 bound_input_manifest=rec(d/'input_hashes.json'),native_object_dump=rec(d/'native_objects.json'),metadata=rec(d/'file_metadata.json'),
 native_data_checks=rec(d/'value_checks.json'),independent_scripts=[rec(Q/n)for n in ['inspect_figure_objects.m','check_figure_files.py','check_figure_values.py']],
 figures=14,native_data_objects_matched=values['native_data_objects_matched'],all_raw_peak_profiles_regenerated=20,
 actual_visual_inspection=dict(color_exports=14,grayscale_exports=14,native_pdf150dpi_previews=14,
 method='Each existingPNG/grayscalePNG viewed individually; each160mm-targetPDF rasterized withPyMuPDF at150dpi and viewed. This is standalone final-width review, not final manuscript embedding.'),
 figure_reviews=rows,findings=[dict(severity='MINOR',figure='raw_q1_coherent_change',panel='b',
 issue='North-west legend right edge overlaps/touches the NIR rising trace near0s in the final-widthPDF.',
 requested_fix='Relocate only this legend to a verified clear position, then re-export this figure inMATLAB and recheck color/grayscale/PDF.')],
 metadata_notes=['ActualPDFwidth160.161mm is160mmexportpoint rounding. MainPDFtext is7.5pt and exponent spans6pt; verified readable, not claimed uniformly8pt.',
 'Heatmaps contain embedded raster image cells while text remains searchable; PDF/SVG containers are not described as universally all-vector.',
 'Native savedFIGreopening may recompute automatic limits/ticks; source data matched and actual exportedPNG/PDF inspected.',
 'An initial QAmetadata assertion assumed exact<0.1mmwidth and>=7.8ptfont; these were reviewer assumptions rather than competition requirements. Actual dimensions/fonts inspected and recorded; no author output changed.'],
 pending=['Single local legend fix/recheck','Clock figure after fullD','Per-figure final caption/source/claim records','Final report embedding and overallP2']))
