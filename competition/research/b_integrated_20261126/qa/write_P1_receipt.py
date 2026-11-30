from pathlib import Path
from datetime import datetime,timezone
import hashlib,json
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
def js(p):return json.loads(p.read_text(encoding='utf8'))
check=js(Q/'p1_independent_v1/checks.json');m1=js(Q/'M1.json')
assert check['status']=='PASS_INDEPENDENT_MINIMAL'and check['actual_exit_code']==0 and m1['status']=='PASS'
assert sha(S/'src/integrated_q3.py')==check['source_sha256']=='84a3374053f18d67d1fb3a1580a7b56b7b57c56de685a947ea33a9806dae0435'
for x in m1['input_snapshots']:assert sha(R/x['path'])==x['sha256']
current=[S/'src/integrated_q3.py',S/'src/common.py']
inherited=[R/'competition/research/b_deep5h_20261126/src/common.py',R/'competition/src/b/full10/refinement_common.py',
 R/'competition/src/b/full10/refinement_featurebank.py',R/'competition/src/b/full10/feasibility.py']
record=dict(schema_version=1,record_type='independent_incremental_minimal_implementation_review',gate='P1',status='PASS',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Actual same-function20-round four-heat180s verticalslice, directraw-feature construction and independentfits/metrics/leakage tests. Full150-roundten-heat/domain/finalbundle mode was read-only inspected, not executed or accepted as a numerical result.',
 prerequisite=bind(Q/'M1.json'),source_snapshots=[bind(p)for p in current],inherited_source_snapshots=[bind(p)for p in inherited],
 evidence=[bind(Q/'check_P1_independent.py'),bind(Q/'p1_independent_v1/checks.json'),bind(Q/'p1_independent_v1/author_entry.stdout.txt'),
  bind(Q/'p1_independent_v1/author_entry.stderr.txt'),bind(Q/'p1_independent_v1/per_heat_metrics_recomputed.csv'),
  *[bind(S/'results/minimal_qc_v1'/n)for n in ['executed_integrated_q3.py','checks.json','choices.json','predictions.csv','per_heat_metrics.csv','macro_metrics.csv']]],
 actual_execution=dict(command=check['command'],exit_code=0,independent_check_seconds=check['seconds'],
  authors_minimal_report_seconds=js(S/'results/minimal_qc_v1/checks.json')['seconds'],
  scope='The independentchecks walltime includes actualCLIreplay,104directgasfits,numericalchecks and oldfreezehashes; not a full-study runtime.'),
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 actual_results=dict(real_heats=4,real_frames=1444,gas_prediction_rows=14440,max_iter=20,independent_single_gas_fits=104,
  prediction_max_difference=0.,per_heat_metric_rows=80,macro_metric_rows=20,
  selected_inputs=[dict(held=x['held'],selected=x['selected'])for x in check['independent_outer_inner_replays']],
  causal_prefix_checks=20,frozen_old_artifacts_checked_before_and_after=2827),
 confirmed=[
  'FromprojectROOTthe requestedminimal--outputminimal_qc_v1commandactuallyexit0. Predictions,perheat/macroCSVandchoicesarebyte/valueidenticaltotheauthorminimalrun,excepttimingmetadata.',
  'RawNPZrecords independently rebuiltbrightness4andcontrast6usingcausalmedian/EMA,andC/q10usingrawendpointdifferences.Allfourfloat32featurematrices exactlymatchthenewimplementation;5/6columnordersandfirst0–10s q10semanticsarecorrect.',
  'Allfourheldheats hadindependentdirectsklearn20-roundfitsforfixedmodelsandallthreeinnerOOFgroups:104single-gasfits. Everyfixedrawpredictionmaxdifference0;innergasmacroRMSE,normalization,Jandselectedinputindependentlymatch.',
  'Innertrain/validationgroupsaredisjoint,eachsourceheatvalidatesonceandtheouterheldheatisabsent. Selectedfusioncopiesonejointlychosenfixedinputforbothgases.',
  'Twentyactualprefix/futuremutationcheckscovert=0,0.5,9.5,10,50sacrossfourheats.Allfeatureprefixesareexactlyunchanged;held6C02059labelsreplacedthroughactualouter_foldleaveitschoiceandpredictionsunchanged,extendingtheauthor6B03205check.',
  'IsolatedQA-onlyfixturesverifyclippedratherthanrawloss,equalheatweighting,explicit0/0andpositive/0ratios,andtiesat0,0.5e-12and2e-12withdeclared5-dimensionalpreference.Thesearefunctionprobes,notcompetitionperformanceevidence.',
  'All80savedperheatrowsand20macrorowsrecomputedusingoriginalunits,nonnegativepredictionsandmatchingnativegridvolumeintegrals.',
  'Botholdmanifestsandall462+2365listedartifactswerehashedbeforeandafter;unchanged. Nooldcache/writeriscalled:inputsandlegacyhelpersareloadedread-only;allactualnewoutputsareundertheintegrationdirectory.',
  'Fullmodeusesthesameouter_fold/select/fitfunctionswithfixed150budget. Bothdomaintrain/CV/targetmasksusev>=60andselectonlysources.AlltenCVselectionprecedesfinalalltenfit;trainingaccuracyisnotreportedasvalidation.OldfullH0perkeyreplayandjoblibroundtripassertionsarepresent.'
 ],
 rework=dict(required=False,return_to_role=None,remaining=[]),
 next_gate=dict(allowed='Run the declared full integration experiment on this accepted source hash',
  required_after_run='Independent P2 numeric/source/replay/recommendation review, with scoped M1 recheck if the contract is materially changed'),
 limits=['ThisP1doesnotclaimfulltenheat/domain/finalmodelnumericalresults,serializedfinalbundleacceptanceorimprovementoveroldbaselines.',
  'Q1/Q2andtheold15MATLABfiguresareinheritedonlywiththeiracceptedscopes;thisP1doesnotredraworacceptnewfigure/paperlayouts.',
  'Authorfileswereunmodifiedbythereviewer;onlynewQAandtheexplicitlyrequestedminimal_qc_v1outputwerewritten.'])
p=Q/'P1.json';assert not p.exists();p.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
assert js(p)['status']=='PASS';print(json.dumps(dict(status='PASS',receipt=bind(p),source=bind(S/'src/integrated_q3.py')),ensure_ascii=False,indent=2))
