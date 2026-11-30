"""Sign only the actually reviewed research addendum, before its immutable freeze."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def binding(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
def js(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,x):assert not p.exists();p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8');print(binding(p))
now=datetime.now(timezone.utc).isoformat()
package=js(Q/'package_final_v1/checks.json');integration=js(Q/'component_integration_v1/checks.json');clock=js(Q/'component_integration_v1/clock_execution_checks.json')
assert package['status']=='PASS_PACKAGE_COMPONENT_CHECKS'and integration['status']=='PASS_COMPONENT_INTEGRATION'and clock['status']=='PASS_CLOCK_EXECUTION_PROVENANCE'
for x in package['bound']:
 p=Path(x['path']);p=p if p.is_absolute()else R/p;assert sha(p)==x['sha256'],x
for x in integration['receipt_bindings']:assert sha(R/x['path'])==x['sha256']
pkg=dict(schema_version=1,record_type='independent_P2_packaging_component',status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',reviewer_task='/root/b_m1_review',reviewed_at_utc=now,
 scope='Actual per-figure-template, runtime manifest, MATLAB clock execution receipt and immutable old-delivery integration; future research-manifest freeze is verified separately.',
 evidence=[binding(Q/'package_final_v1/checks.json'),binding(Q/'component_integration_v1/checks.json'),binding(Q/'component_integration_v1/clock_execution_checks.json'),
  binding(Q/'check_final_package.py'),binding(Q/'check_component_integration.py'),binding(S/'src/package_evidence.py')],
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 counts=dict(figure_records=15,actually_embedded_figures=13,candidates_not_embedded_by_design=2,nested_hash_bindings=404,
  runtime_inputs=16,runtime_dependency_versions=7,previous_frozen_artifacts=462,component_unique_input_files=924,component_input_references=1511,direct_receipt_bindings=77),
 confirmed=['All15records use the actual projectfiguretemplate and bind scientificquestion,panelroles,originalsources,actualdataunits/columnorder,preparation/actualMATLABsource,exports,caption/claimand separate acceptance states.',
  'All15data/finalsize reviews trace to actual independent receipts;13research-report embeddings/captions accepted;2notembeddedbydesign remaincandidate-contractonly. No automatedprecheck is promoted to scientificacceptance.',
  'Actualruntime-manifest skillcommand exit0,16inputhashes,Python/runtime and7dependencyversions independently verified. This wasmanifestgeneration, notrefitting.',
  'Clockactualexecution receipt records the observed MATLABsession48599exit0 and binds6inputs/5outputs. Emptyconsolelogs are disclosed rather than used as exitevidence; start/duration were not invented.',
  'All924uniqueinputfiles in eight componentmanifests rehashed. Only the explicitly accepted q^a-clarificationaddendum differs from its earlier manifest; no unexplaineddrift. All462oldfrozenartifactsremainunchanged.'],
 closed_findings=[dict(item='SpecificCSVunitmetadata',resolution='Actualoxygen/gas/totalvariation/factor/flag/frame/categorydefinitions added; recordsregenerated and allcolumnunitschecked'),
  dict(item='Emptyclockconsolelog',resolution='Actualobservedterminalcompletionreceipt added and bound; no newdrawor fabricatedduration')],
 limitations=['This packaging receipt confers no new model fitting, physical calibration, future manuscript embedding or competition submission approval.',
  'The research manifest must be created after finalP2 and checked read-only against every listed hash; that later integrity result is a distinct appended receipt.'])
save(Q/'P2_package_component.json',pkg)
names=['P2_phase1_numeric','P2_phase2_numeric','P2_context_numeric','P2_DF_numeric','P2_figures_standalone','P2_clock_figure_component','P2_final_report_component','P2_reproduction_component','P2_package_component']
components=[]
for name in names:
 p=Q/(name+'.json');d=js(p);assert d['status']=='PASS_COMPONENT'
 assert all(v==0 for v in d.get('severity_counts',{}).values())
 components.append(dict(binding(p),record_type=d['record_type'],status=d['status'],scope=d['scope']))
gates=['M1','P1','M1_delta2','P1_delta2','M1_deltaD','P1_deltaD','P1_deltaD_runner','M1_deltaE','P1_deltaE','M1_F','P1_F']
for g in gates:assert js(Q/(g+'.json'))['status']=='PASS'
# Bind the accepted author artifact set. Later session/freeze records can be appended,
# but no already accepted scientific file can change without a new scoped review.
artifacts=[]
for p in sorted(S.rglob('*')):
 if p.is_file()and 'qa'not in p.relative_to(S).parts and '__pycache__'not in p.parts and p.name!='research_manifest.json':
  artifacts.append(dict(path=str(p.relative_to(S)),sha256=sha(p),bytes=p.stat().st_size))
snapshot=Q/'P2_accepted_author_artifacts.json';save(snapshot,dict(record_type='accepted_research_author_artifact_snapshot',created_utc=now,
 scope='Existing author files at independentP2 acceptance; subsequent appended execution/freeze records are bound by the finalresearchmanifest',artifacts=artifacts,artifact_count=len(artifacts)))
report=js(Q/'P2_final_report_component.json');audit=js(Q/'evidence_replay_independent_final_v1/checks.json')
assert sum(x['prediction_rows']for x in audit['prediction_replays'])==4312970
P2=dict(schema_version=1,record_type='independent_final_P2_research_addendum_acceptance',gate='P2',status='PASS',reviewer_task='/root/b_m1_review',reviewed_at_utc=now,
 scope='Completed ten-heat developmental research addendum in b_deep5h_20261126: actual numerical results, conditional derivations, MATLAB figures, Chinese research reportv2, bilingual revision notesv3, evidence/reproduction entry and provenance packaging. This is not acceptance of a future formal English competition manuscript or submission.',
 represented_stage='Research addendum, independent final review; elapsed requested research duration is managed separately and is not inferred from this receipt timestamp.',
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),unresolved_issues=[],
 prerequisite_gates=[binding(Q/(g+'.json'))for g in gates],components=components,
 integration=binding(Q/'component_integration_v1/checks.json'),accepted_author_artifact_snapshot=binding(snapshot),
 actual_final_outputs=[binding(S/p)for p in ['五小时深化研究报告.md','论文修订建议_中英对照.md','机理与评价口径澄清.md',
  'results/reports/B_deep_research_report_final_v2.pdf','results/reports/B_manuscript_revision_notes_final_notes_v3.pdf',
  'logs/repro/figure_records_index.json','results/复现清单.json','阅读与复现说明.md']],
 previous_frozen_authority=dict(binding(R/'competition/results/b_full10_20261126/delivery_manifest.json'),artifacts_independently_rehashed=462,untouched=True),
 checked_result_counts=dict(saved_prediction_rows_rescored=4312970,note='Gas rows across declared models/supports, not independent observations',
  actual_heats=10,actual_raw_frames=13589,raw_spectral_nodes=27816683,figure_records=15,report_embedded_figures=13,
  report_tables=22,numeric_report_tables=21,report_pages=15,bilingual_sections=12,bilingual_pages=3),
 substantive_acceptance=['Q1record-domainreconstruction and perturbation/natural-alteration evidence are kept distinct from unknowncleantruth. Coherentprotection and censoredlowerbounds retained; lowrankcomparison includesunfavorableerrors and nofinite-latentpeak claim.',
  'Q2integral/flowconsistency,physicalcurvature/gapchecks,rawtail scenarios,causal-originonset and686-stateclock evidence are numerically and mathematically scoped. They do not confertrueinstantaneousflow or puretransportidentification.',
  'The fixedHGB20s/250m3selection preference and improvedsame-state averagealignment are positivelyreported. Broadnear-optima,response-mapdifference,oxygeninputforalignment andlaterclockreceivers restrictphysicalinterpretation.',
  'Q3full/common/clock supports,source-only transforms/nestedselection,macro aggregation andvolumeintegrals wereindependently checked. Strongoxygen/timecontrols,smallCO2residualbenefit,worseCOandadversedomaintransfer remainvisible.',
  'Historicalone-heatprelabelpredictionchronology andallcandidates/scoresarepreserved separately; repeatedten-heatdevelopment isnotrelabeled anewblindtest.',
  'Allactualscientificfigureswere drawn/exportedinMATLAB; values,nativeobjects,color/grayscale,final-sizePDFand13research-reportembeddingswerechecked. Source/data/figure/caption/claim/reviewstatesarebound.',
  'DefaultreproductionCLIactuallyrecomputedsavedpredictionsandprovenance; five sourcebindingfaultschemarejections and13jobplanwerechecked. Fullchainrefit isavailable but wasnotclaimedexecutedbythisfinalaudit.'],
 closure_of_historical_component_pending_scopes=dict(full_D_and_F='P2_DF_numeric',clock_standalone='P2_clock_figure_component',final_report_and_13_embeddings='P2_final_report_component',reproduction_entry='P2_reproduction_component',figure_records_and_runtime='P2_package_component'),
 actual_review_boundaries=['Independent representative full-budget fits and complete saved-output/selection/arithmetic replays are specified in componentreceipts. No claim that every inner estimator grid was independently refitted.',
  'No new physical truth, instrument calibration, independent future production test, deployed latency, furnace-state/control performance or globally best model is accepted.',
  'Originalcheckpoints,failures,QA rework andsupersededversions remain retained; onlynamedfinaloutputsare accepted. No authorfile was editedbytheQCagent.',
  'FormalEnglishpaperlayout/pagebudget,finalsubmissioncitations/disclosures,commitmentletter/signaturesandupload are outside thisresearchaddendum acceptance.'],
 freeze_handoff=dict(state='READY_FOR_AUTHOR_MANIFEST_FREEZE',
  requirement='After writing any truthful finalsessionrecord, freeze research_manifest.json including thisP2. Then run qa/check_research_freeze.py read-only; append its distinct integrity receipt without modifying frozen files.',
  manifest_integrity_not_yet_claimed=True))
save(Q/'P2.json',P2)
