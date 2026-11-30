from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
def js(p):return json.loads(p.read_text(encoding='utf8'))
check=js(Q/'p2_result_v1/checks.json');assert check['status']=='PASS_INDEPENDENT_FULL_RESULTS'and check['direct_full_budget_single_gas_fits']==336
for x in check['inputs']:assert sha(R/x['path'])==x['sha256']
summary=js(S/'results/summary_v1/summary.json');assert summary['source_sha256']==sha(S/'src/summarize_integration.py')
sources=[S/'src/integrated_q3.py',S/'src/common.py',S/'src/summarize_integration.py']
artifacts=[]
for folder in ['full_v1','summary_v1']:
 for p in sorted((S/'results'/folder).iterdir()):
  if p.is_file():artifacts.append(bind(p))
outer=[r for r in check['selection_checks']if r['protocol']=='full_H0'];counts={k:sum(r['selected']==k for r in outer)for k in ['C_brightness5','fusion_brightness6']}
final=next(r for r in check['selection_checks']if r['protocol']=='all_ten_for_new_heat')
record=dict(schema_version=1,record_type='independent_incremental_P2_result_component',gate='P2_result',status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Actual fixed150-roundten-heat LOHO, source-only commonH0domaintransfer, all-teninternalCV/finalmodel, oldanchors and eight savedsummarytables. Finalintegratedexplanation/PDF, publicwrapperruntime records and finalauthorfreeze are reviewed separately.',
 prerequisite=bind(Q/'P1.json'),source_snapshots=[bind(p)for p in sources],
 evidence=[bind(Q/'p2_result_v1/checks.json'),bind(Q/'p2_result_v1/author_entry_checks.json'),bind(Q/'check_P2_results.py'),bind(Q/'run_P2_author_entry.py'),
  bind(Q/'p2_result_v1/per_heat_recomputed.csv'),bind(Q/'p2_result_v1/macro_recomputed.csv')],result_artifacts=artifacts,
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 actual_execution=dict(independent_author_entry=check['author_entry']['command'],exit_code=0,
  replay_seconds_including_freeze_checks=check['author_entry']['seconds_including_freeze_checks'],
  independent_raw_reconstruction_fit_and_checks_seconds=check['seconds'],
  direct_single_gas_fits=336,max_iter=150,note='BothactualCLIreplayandseparatelyimplementedfull-fitting/referencechecksran; no fullfitwasinferredfromsavedmetricsalone.'),
 counts=dict(heats=10,raw_frames=13589,prediction_rows=259780,per_heat_metric_rows=400,macro_metric_rows=60,source_only_selection_records=13,
  old_anchor_prediction_rows=81534,summary_csv_tables=8,old_frozen_artifacts_checked=2827),
 final_selection=dict(outer_input_counts=counts,all_ten_input=check['final_input'],all_ten_trials=final['independent_trials'],
  final_models_compared=['oxygen_CO2','oxygen_CO','contrasts6_CO2','contrasts6_CO','C_brightness5_CO2','C_brightness5_CO'],all_final_prediction_differences=0),
 confirmed=['Independentlyrebuiltalltenrawfeaturematriceswithcausalmedian/EMAandendpointq10;allfourbanksareexactlyequalfloat32totheauthorextractor.',
  'Directindependent336single-gas150-roundfitsrecreatedalltenoutermodels,allinnerOOFselectionsteps,bothsource-onlydomainsandall-tenfinalCV/models. All259780rawpredictionsmatchwithmaximumdifference0;all13choicesandtriallossesmatch.',
  'Domainfit,CVandscoreallusev>=60;targetheatsareabsentfromsources.AlltenfinalCVselects5dimensionsalthough7outerfoldsselect6and3select5;itdoesnotselectthefinalinputbyouterwinnercounts.',
  'All400perheatand60macrorowsrecomputedwithnonnegativeclipping,equalheataggregationandmatchingwindowintegrals.Maskedtargetsarenotmisrepresentedastrainingremoval.',
  'OldC/contrast6/6-dimensionalfusionfullH0anchorsrejoinedone-to-oneonall81534gasrows:truth,rawandclippedpredictionsallmaxdifference0.',
  'Serializedsixgasmodelsagreewithindependentall-datafitsandtheCLIreplaybundlebypredictionequality.Finaltrainingaccuracywasnotcalculatedorofferedasvalidation.',
  'All8summarytablesindependentlyreconstructed,includinginheritedQ2totals/correlationsandk_on/qearlyscenarios.k_onindependentlyrecomputedfromraw10searlyOLSandonsetevents.',
  'Botholdmanifestfilesand462+2365listedartifactsareunchangedbefore/afterthereplayandafterindependentchecks;reviewerwroteonlynewQAandtheexplicitlyrequestedfull_qc_v1directory.'],
 rework=dict(required=False,remaining=[]),
 limits=['Thetenheatsremainreuseddevelopmentdata;thisdoesnotestablishnewblind/external/deployedperformance.',
  'InheritedQ1/Q2curvesand15scientificfigureswerenotredrawninthisincrement.Thefinalexplanationmustretaintheselimitsandseparatefixed5-dimensionalcandidate/selector/finalall-datafit.',
  'Thisistheresultcomponent,notyetthefinalintegratedP2orformalcompetitionpaper/submissionacceptance.'])
p=Q/'P2_result.json';assert not p.exists();p.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');assert js(p)['status']=='PASS_COMPONENT'
print(json.dumps(dict(status=record['status'],receipt=bind(p),counts=record['counts'],final_selection=record['final_selection']),ensure_ascii=False,indent=2))
