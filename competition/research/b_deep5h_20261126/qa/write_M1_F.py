"""Independent contract-only elapsed-time baseline gate; no author code/fits."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):
 p=Path(p);return dict(path=str(p.relative_to(ROOT)).replace('\\','/'),sha256=sha(p))
contract=S/'时间基线补充合同.md';snapshot=Q/'M1_F_contract_snapshot.md';assert not snapshot.exists();snapshot.write_bytes(contract.read_bytes())
oldmanifest=ROOT/'competition/results/b_full10_20261126/delivery_manifest.json'
assert sha(oldmanifest)=='8875e4d08dbfea0e4fdf21d50b1da884bcb31b0647c3c30d0158463067a220ee'
r=dict(schema_version=1,record_type='independent_M1_elapsed_time_baseline_contract_receipt',gate='M1_F',status='PASS',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Contract-onlyFbaselineaddition,proposed21:24beforethedeclared21:30candidatecutoff. NoFimplementation,smallrealP1,fullfit,outcome,figure,finalreportoroverallP2acceptance. Reviewerwritesunderqaonly.',
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 contract=rec(contract),preserved_snapshot=rec(snapshot),accepted_old_manifest=rec(oldmanifest),
 prior_numeric_components=[rec(Q/n)for n in ['P2_phase1_numeric.json','P2_phase2_numeric.json']],
 comparison_sources=[rec(S/'results/ablation_v1/macro_metrics.csv'),rec(S/'results/ablation_v1/predictions.csv')],
 confirmed=[
  'ElapsedtfromthefirstobservedframeisavailableatH0anddoesnotrequirefinalduration,endtime,finaloxygenorfuture-normalizedprogress. Inputsaret/1000,C/1000andordered[C/1000,t/1000];allthreearefixedparallelcandidates,nottest-selectedwinners.',
  'One-dimensionaltversusCone-dimensionalCissame-familyanddimensionmatched;two-dimensionalC+tcanassessextrapredictivevalueconditionalontwithinthisbudget. Neithercomparisondemonstratescausaloxygen/timeeffects.',
  'FullH0uses13589targets/model/gaswith13446inthesensitivitymask;commonH0restrictsbothtrainingandreceivertargetstov>=60sanduses12389/12246. Thesetwosupportsarenotinterchangeableandarenotmerelyposthocrowcutsfromonefit.',
  'Tenwhole-heatouterfoldsuseonlythenineotherheats;bothgaslabelsremainraw,clippingisfixednonnegative,andthe143tailrowmaskchangesscoringonly. Itmustnotaffecttrainingorinputconstruction.',
  'HGB150iterations/7leaves/minleaf50andallotherfixedparametersmustmatchtheexistingfrozenHGBsettings. NoinnerselectionisneededbecauseallFinputs/parametersarefixed;noouterwinnercanbeintroducedafterthescores.',
  'Per-heatmetrics,equal-heatmacroRMSEandwindowvolumesmustuseidenticaltime/targetsupports. Integrationjoinsnativeadjacent0.5ssegmentsanddoesnotbridgegaps. Volumeerrorandpointwiseerrorremainseparate.',
  'TheCandbaselineCpredictionsmustmatchtheexistingidentical-supportC-onlycurvewithin1e-10;thisisareplaycontrol,notnewindependentrepeat. OriginalfullH0/commonH0outputsarepreserved.',
  'Theadditionisexplicitlypost-existing-development-resultbaselinework,notpreregisteredoranewblindtest. Newcandidatesstop21:30;nonewfigureisplanned,andunfavorableoutcomesmustremain.',
 ],
 expected_complete_counts=dict(protocols=2,inputs=3,heats=10,gases=2,evaluations=2,
  two_output_outer_fits=60,single_gas_estimators=120,prediction_gas_rows=155868,
  per_heat_metric_rows=240,macro_metric_rows=24),
 P1_required=[
  'Useactualfour-heatprefixeswithasmalliterationbudgetthroughthesameFexecutionfunction;logs/sourcehashesandactualfitsettingsmustbepreserved.',
  'Checkt/Cfeaturecolumnsagainsttherawrecordsandfixedcolumnordering;noheat-endnormalization,hiddenfinalquantityorunknownfuturetimestamp.',
  'Mutateonlytheouter-heldheatgaslabels:features,otherninetrainingarraysandthatfoldpredictionsmustremainunchanged. Training-labelchangesmaylegitimatelyaffecttrainedmodelsandarenotaleakagetest.',
  'Independentlyfitatleastonesingle-gassklearnmodelandcomparepredictions;testwhole-heatisolationandearliesttargetinputavailability.',
  'BindcurrentFsource,common.py,frozenHGBdependency,rawindexandneededupstreamsame-supportbaselinehashesbeforerunningthefull60fits.',
 ],
 not_accepted=['AuthorFcode','ActualFminimalorfullfits','Fempiricalperformance','Finalreportsorfigures','OverallP2'])
p=Q/'M1_F.json';assert not p.exists();p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(rec(p)),flush=True)
