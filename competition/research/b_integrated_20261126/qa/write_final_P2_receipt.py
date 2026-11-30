from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];D=R/'competition/research/b_deep5h_20261126'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
def js(p):return json.loads(p.read_text(encoding='utf8'))
component=js(Q/'P2_result.json');final=js(Q/'p2_final_v1/checks.json');assert component['status']=='PASS_COMPONENT'and final['status']=='PASS_FINAL_DELIVERY_CHECKS'
for x in final['inputs']:assert sha(R/x['path'])==x['sha256']
freeze=S/'integration_manifest.json';manifest=js(freeze);assert sha(freeze)=='6df39f3624ef5e8cb7ea169cb21397d74e9d99eea975594bab5dba176b5df7bf'and len(manifest['artifacts'])==43
for row in manifest['artifacts']:assert sha(S/row['path'])==row['sha256']and (S/row['path']).stat().st_size==row['bytes']
old=[]
for p,base,count in [(R/'competition/results/b_full10_20261126/delivery_manifest.json',R,462),(D/'research_manifest.json',D,2365)]:
 d=js(p);assert len(d['artifacts'])==count
 for row in d['artifacts']:assert sha(base/row['path'])==row['sha256']
 old.append(dict(bind(p),artifacts_verified=count))
assert sha(S/'logs/model_contract_accepted_v7.md')==js(Q/'M1.json')['input_snapshots'][0]['sha256']
record=dict(schema_version=1,record_type='independent_final_incremental_integration_P2',gate='P2',status='PASS',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Current-data integrated technical solution and boundednewQ3experiment: verifiedmodelselection/results/finalinference, completeChineseexplanationv3PDF, usageinstructions, runtime/reproductioncomposition and43-itemfrozenauthordelivery. Q1/Q2areinheritedwiththeirexistinglimits. Thisisnotanewfullpaperornewfigure-productionassignment.',
 prerequisites=[bind(Q/'M1.json'),bind(Q/'P1.json')],result_component=bind(Q/'P2_result.json'),
 final_delivery_checks=bind(Q/'p2_final_v1/checks.json'),independent_scripts=[bind(Q/'check_P2_results.py'),bind(Q/'check_P2_final_delivery.py')],
 integration_freeze=dict(bind(freeze),frozen_author_files_verified=43),inherited_authorities=old,
 accepted_final_outputs=[bind(S/p)for p in ['题目分析报告.md','术语表格.md','模型与结果使用说明.md',
  'results/reports/B_integrated_solution_integrated_v3.pdf','results/reports/B_integrated_notation_notation_contract_v2.pdf',
  'results/full_v1/new_heat_models.joblib','results/full_v1/predictions.csv','results/full_v1/choices.json',
  'results/full_v1/macro_metrics.csv','results/summary_v1/primary_metrics.csv','results/复现清单.json']],
 source_snapshots=final['source_snapshots'],inherited_source_snapshots=js(Q/'P1.json')['inherited_source_snapshots'],
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),unresolved_issues=[],
 actual_review=dict(independent_successful_full_core_CLI=True,independent_full_budget_single_gas_fits=336,
  prediction_rows_compared=259780,prediction_max_difference=0.,per_heat_metric_rows=400,macro_metric_rows=60,
  old_anchor_predictions=81534,old_anchor_max_difference=0.,independent_summary_csv_tables=8,
  actual_final_PDF_pages_viewed=4,actual_notation_PDF_pages_viewed=1,report_tables=5,numeric_report_tables=4,
  raw_input_hashes_checked=10,runtime_dependency_versions_checked=6,four_key_API_heats=10,API_prefix_lengths=[1,21,101],API_max_difference=0.,
  old_listed_artifacts_rehashed_at_final_signoff=2827,new_frozen_author_files_rehashed=43),
 M1_final_contract_revalidation=dict(status='PASS',accepted_contract_archive=bind(S/'logs/model_contract_accepted_v7.md'),
  final_explanation=bind(S/'题目分析报告.md'),
  conclusion='Sameacceptedphysical/statisticaldefinitions,5/6inputorder,fixedHGBbudget,equalrowtraining/equalheatevaluation,clippedjointJ,source-onlydomainsandfinalall-tenCV.Refinedbrightnessformulaisequivalenttoactualsource.Verifiedresultsandexplicitinherited-outputboundarieswereadded;nonewmodelrulewasintroduced.'),
 verified_recommendation=dict(final_input='C_brightness5',gas_order=['CO2','CO'],feature_order=['C/1000','brightness_EMA4','brightness_EMA20','brightness_EMA60','brightness_EMA20_minus_running_max'],
  all_ten_CV_J5=0.9458035907073281,all_ten_CV_J6=0.9828572788679544,outer_input_counts=dict(C_brightness5=3,fusion_brightness6=7),
  interpretation='Final5inputcomesfromall-teninternalCV,notouterwinnercounts.Fixed5candidateerrorsandthe5/6selectionstrategyerrorsareseparatelyreported;theall-datafititselfhasnonewtestscore.'),
 reproduction_boundary=final['reproduction'],
 confirmed_interpretation=['Thecurrent-datarecommendationisconditionalonthedeclaredcandidate/input/budget/losses,notaglobaloptimumornewuntouchedtest.',
  'SelectorCO2macroimprovementandCOdegradation,bothgasvolumechanges,unfavorableheatsandadversedomaintransferarereturnedwiththeiractualsupports.',
  'The0smodeliscurrentanalyzerreadoutsoftsensing,notautomaticallyfutureforecastingortruefurnacestateestimation;gaslabelsarenotrequiredbythe4-arraypredict_heatAPI.',
  'Rawcountermean116.930,incrementmean115.368andfittedk_on110.869m3remainexplicitlydistinct.Theonsettableandclockalignmentareseparateapparentscales,notpuretransportcalibration.',
  'Q1M3repairdataandcomparisonsareinherited;oldT9ten3DplotsarenotrenamedasM3redraws.ThetechnicalreportcorrectlystateswhatmustberenderedlaterifthenewQ1definitionisusedinaformalpaper.',
  'All15deep-researchMATLABfiguresretainonlytheirfrozenacceptancescopes.Noscientificfigurewasnewlydrawnorembeddedbythisintegration;onlyPDFpagepreviewswerecreatedforQA.',
  'The43frozenauthordeliveryfilesandbotholderauthoritiesremainunchanged.FinalQAisappendedoutsideauthorfreezeanddoesnotrewriteauthorfiles.'],
 rework=dict(required=False,remaining=[]),
 scope_exclusions=['FutureformalEnglishpaperwriting/typesetting,submissionsignatures/disclosures/uploadarenotthisrequestandarenotacceptedbythisP2.',
  'NewM3ten-heat3Dexports,newindustrialtruthornewexternal/deploymentvalidationwerenotperformedorclaimed.',
  'Asrequestedaftertheactualindependentfullreplay,thepublicwrapperwascheckedbycomposition/staticinspectionandmatchedauthoroutputs,ratherthanclaimingathirdsuccessfulidenticaltrainingrun.'])
p=Q/'P2.json';assert not p.exists();p.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');readback=js(p)
assert readback['status']=='PASS'and not readback['unresolved_issues']
print(json.dumps(dict(status=readback['status'],receipt=bind(p),manifest=bind(freeze),final_PDF=bind(S/'results/reports/B_integrated_solution_integrated_v3.pdf')),ensure_ascii=False,indent=2))
