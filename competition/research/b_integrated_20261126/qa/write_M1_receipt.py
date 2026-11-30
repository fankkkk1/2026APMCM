"""Record the independent incremental contract review; never fit author models."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json
import pymupdf as fitz
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
def js(p):return json.loads(p.read_text(encoding='utf8'))
md=S/'题目分析报告.md';terms=S/'术语表格.md'
assert sha(md)=='51175f58e328dab84f6968872a20c89ab2f6f2aecfda9628972746e9de14683f'
assert sha(terms)=='a67a80c08d361a92126dece67ecbb5c111d4147bc577974471e1d24e1850415e'
renders=[]
for name in ['render_contract_v7.json','render_notation_contract_v2.json']:
 record=js(S/'logs'/name)[0];assert record['returncode']==0 and not record['stderr']
 assert sha(S/record['source'])==record['source_sha256']
 assert sha(S/record['derived'])==record['derived_sha256']
 assert sha(S/record['output'])==record['output_sha256']
 with fitz.open(S/record['output'])as doc:assert len(doc)==record['pages']
 renders.append(dict(record=bind(S/'logs'/name),output=bind(S/record['output']),pages=record['pages'],actual_exit_code=0))
previous=R/'competition/results/b_full10_20261126/delivery_manifest.json'
deep=R/'competition/research/b_deep5h_20261126/research_manifest.json'
assert sha(previous)=='8875e4d08dbfea0e4fdf21d50b1da884bcb31b0647c3c30d0158463067a220ee'
assert sha(deep)=='6c4ee77f24b06db4e4cb5ac1a356721fa2854d6c8f2a3eee632d72e0f8f1277b'
assert len(js(previous)['artifacts'])==462 and len(js(deep)['artifacts'])==2365
old=R/'competition/research/b_deep5h_20261126'
sources=[old/'src/common.py',old/'src/q3_ablation.py',old/'src/q3_representation.py',
 R/'competition/src/b/full10/refinement_featurebank.py',R/'competition/src/b/full10/refinement_common.py',
 R/'competition/src/b/full10/feasibility.py',R/'competition/src/b/full10/refinement_counter.py',
 old/'results/ablation_v1/macro_metrics.csv',old/'qa/P2.json',old/'qa/P2_context_numeric.json',old/'qa/P2_reproduction_component.json']
text=md.read_text(encoding='utf8')
for phrase in ['sample_weight=None','所有选择损失均使用统一截零后的预测','t=0','q_{10}=0','源域训练、内部CV及目标域评分均使用共同H=0支持','不另报训练准确率作为验证']:
 assert phrase in text,phrase
record=dict(schema_version=1,record_type='independent_incremental_model_contract_review',gate='M1',status='PASS',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Read-only review of the integrated solution contract and notation, focused on the narrowly added full-H0 C_brightness5 validation and jointly selected5/6-input HGB; inherited Q1/Q2 evidence and current mathematical rendering checked. No new estimator implementation, P1, full computation or final-result acceptance is implied.',
 input_snapshots=[bind(md),bind(terms)],source_evidence=[bind(p)for p in sources],
 independent_raw_counter_recheck=dict(record=bind(Q/'m1_onset_counter_recheck.json'),per_heat=bind(Q/'m1_onset_counter_recheck.csv'),
  mean_initial_counter_m3=1.562,mean_event_counter_m3=116.930,mean_event_progress_increment_m3=115.368,threshold_CO2_m3_s=1),
 inherited_authorities=[dict(bind(previous),artifacts=462),dict(bind(deep),artifacts=2365)],
 status_evidence=dict(actual_PDF_renders=renders,visual_review=dict(contract_final_pages=3,notation_final_pages=1,
  actual_viewed_contract_v3_pages=[1,2,3],actual_viewed_v5_pages=[3],actual_viewed_final_v7_pages=[2],
  final_v7_pages1_3_pixel_identical_to_viewed_v5=True,final_v5_pages1_2_pixel_identical_to_viewed_v3=True,actual_viewed_notation_v2_pages=[1],notation_rows=20,
  mathematical_symbols='PASS: standard subscripts/superscripts, integrals, inverse clock and joint selection objective readable; no raw symbolic Markdown source remains in notation table',
  source_hash_visibility='PASS: both64-character inherited manifest hashes now separately displayed without clipping'),
  preview_comparisons=[bind(Q/'m1_render_v1/v5_comparison.json'),bind(Q/'m1_render_v1/v7_comparison.json')]),
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 confirmed_contract=[
  'Allthree original questions remain covered. Q1offline centered cleaning doesnotfeed Q3online features; piecewisebilinear interpolation preserves nodes/range onobservedcells, and saturatednodes remain recordedlowerbounds ratherthan identifiedlatentpeaks.',
  'Q2qandChat shareone nonnegativeintegralspline. The stated scaledHuber objective and coefficientsecond-differencepenalty match feasibility.oxygen_spline and remain distinct from the later physicalcurvature experiment; C(0)offset, nonnegativegasclipping and exactintegrals have inheritedevidence.',
  'The fixed10searlyOLS onsetscale and later generalizedinverseclock are separate estimands; qa=dCa/dt isnotinterchanged with offlineq. Independentrawthresholdrecheck distinguishes meanC(event)=116.930 from mean[C(event)-C(0)]=115.368 and k_on=110.869. Prior prediction-alignment preference isnotpromoted to purephysicaldelay.',
  'The actual inherited93bank defines brightness as zero-based88:92 and contrasts82:88. C_brightness5 order[C/1000,brightness4] and fusion_brightness6 order[brightness4,C/1000,q10/10] match reviewedsource. Early q10 windows useonlyavailablehistory and startatzero.',
  'HGBbudget isfixed150rounds/0.05/7leaves/minleaf50/L2=1/noearlystop/seed20261126, with separate gasestimators sharing one selectedinput. All inner/outer/finalfits useequalrowweights; losses arecalculated after nonnegativeclipping.',
  'Ten outer heldheat folds isolate evaluation. ThreefoldGroupKFold isinsideeachsourcecollection. J compares gas-specificequalheatmacroRMSE relative to matching innerCbaselines; smallerJselects between5/6inputs withdeclared5-dimensionalties and explicitzero-denominator semantics. Fixedcandidate minima and nestedselector scores staydistinct.',
  'Bothdomain-directions train/select solelyon sources; sourcefit,CVandtargetscore allusev>=60s. Finalalltenheatinputselection precedesalltenheatfit, whose trainingaccuracy isnotreported asvalidation.',
  'ExistingC,contrast6andfusion_brightness6 fullH0predictions mustbereplayed perkey within1e-10. Fouractual180sprefixes/20rounds, independentonegasrefit, causalprefix/heldlabelmutations and groupledgerchecks precede fullruns.',
  'Onlythe narrow newexperiment isauthorized by thiscontract; alltenheatsremain developmental. Inheritedcurves/figures arenotclaimed newlyrecomputed, and nofuturegeneralization/globaloptimality orformalpaper/submissionapproval isasserted.'
 ],
 closed_findings=[
  dict(item='Rawsymbols and setnotation',resolution='Inline/displaymath delimiters and calS training-setnotation corrected in bothauthorMDfiles; actualformulas and20-rownotationtable viewed.'),
  dict(item='Executablecomparison details',resolution='Equalrowweights, clippedJ, q10startuphistory and identicalsource/targetdomainsupport explicitly specified.'),
  dict(item='InheritedQ2penaltydefinition',resolution='Scale and coefficientsecond-differenceobjective pinned to actualoldsource, withoutrelabeling itphysicalcurvature.'),
  dict(item='Sourcehashlineclipping',resolution='Addinginlinespace alone leftv4unchanged. v5placedhashesonseparatelines; actualpage3view confirms closure and finalv7page3ispixelidentical. Priorfailedrenders/logs retained.'),
  dict(item='Rawcounterversusprogressincrement',resolution='v6brieflycalled115.368theeventcountermean. Independentfirstthreshold-crossingdetectiononalltenrawNPZfilesconfirmed116.930rawcounter,1.562initialcounterand115.368incrementmeans; finalv7statesbothquantitiescorrectlyandremovestheincorrectold-nineheatattribution.')],
 rework=dict(required=False,return_to_role=None,remaining=[]),
 next_gate=dict(allowed='Implement and run the minimal P1 verticalslice only',full_run_requires='Independent P1 PASS on the actual implementation',
  P1_checks=['Exact5/6columnorder,dtypeandoldfeaturesemantics','Trueprefixinvariance includingfirstframe/q10earlywindows',
   'Heldgas-labelmutation leaves itsinputchoice/predictions unchanged','Innergroupdisjointness and equalheatJ recomputation',
   'Atleastone independent20-roundsingle-gasfit','No fit/output writes into either frozenauthority']),
 limits=['M1 accepts the declared model/validation contract, not yet code or claimed numerical improvement.',
  'KnownQ1/Q2method/results rely on the separately accepted frozen component scopes; no newall-modelrefit was run for thiscontractreview.',
  'Any substantiveauthorcontract change after these hashes requires scopedM1reverification.'],
 author_files_modified_by_reviewer=False)
p=Q/'M1.json';assert not p.exists();p.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
readback=js(p);assert readback['status']=='PASS'and readback['input_snapshots']==record['input_snapshots']
print(json.dumps(dict(status=readback['status'],receipt=bind(p),contract=bind(md),notation=bind(terms)),ensure_ascii=False,indent=2))
