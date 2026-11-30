"""Bind the actual independent F prefix implementation gate."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2];D=Q/'independent_time_F_v1'
def rec(p):
 p=Path(p);return dict(path=str(p.relative_to(ROOT)).replace('\\','/'),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
checks=json.loads((D/'checks.json').read_text(encoding='utf8'));assert checks['status']=='PASS'
source=S/'src/q3_time_baseline.py';assert rec(source)['sha256']=='8001f1a63270de68fc88e546fa013d046180e7c521958e3d5103306eb825afdf'
r=dict(schema_version=1,record_type='independent_P1_elapsed_time_baseline_implementation_receipt',gate='P1_F',status='PASS',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Actual four-heat real-prefix minimal run through the same F evaluate function, direct independent estimator fits and held-label isolation. This is not full ten-heat F performance, a new blind test or overall P2 acceptance.',
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 M1_F=rec(Q/'M1_F.json'),
 source_snapshots=[rec(source),rec(S/'src/common.py')],
 inherited_source_snapshots=[rec(ROOT/'competition/src/b/full10/refinement_common.py'),rec(ROOT/'competition/src/b/full10/refinement_featurebank.py')],
 source_snapshot_copy=rec(S/'results/minimal_time_baseline_v1/executed_sources/q3_time_baseline.py'),
 actual_author_run=rec(S/'results/minimal_time_baseline_v1/run.json'),actual_author_log=rec(S/'logs/minimal_time_baseline_v1.log'),
 independent_checks=rec(D/'checks.json'),bound_input_manifest=rec(D/'input_hashes.json'),independent_script=rec(Q/'check_time_baseline_p1.py'),
 actual_execution=dict(command='.venv\\Scripts\\python.exe -B -X utf8 competition/research/b_deep5h_20261126/qa/check_time_baseline_p1.py',
  exit_code=0,seconds=checks['seconds'],scalar_direct_refits=48,prediction_rows=14448,maximum_prediction_difference=0.0),
 confirmed=[
  'Read the entire F implementation. Inputs are literal current C/1000, elapsed t/1000, and ordered [C/1000,t/1000] float32 arrays. No final heat duration, target label, endpoint-normalized progress or future row enters the input banks.',
  'The actual author minimal execution uses four real heats through t<=180 s, two declared H0 supports, all three inputs and 20 fixed HGB iterations. It completed 48 single-gas fits and exported 14,448 predictions with 24 disjoint source/held fit-ledger rows.',
  'All 48 minimal single-gas models were independently fit using raw-index t/C/CO2/CO data and direct sklearn calls with the exact saved configuration. Every saved key, truth, origin t/C, raw prediction and nonnegative prediction matches; maximum difference is 0.',
  'Every ledger has exactly the other three prefix heats, correct full/common counts and fixed feature order. Literal isolated prefixes at t0 and t60 for each heat give the identical input rows as the full supplied prefix, eight checks in total.',
  'Actual held-heat label mutation changes 6B03205 targets only. Input banks and other-heat training arrays remain unchanged. The same evaluate function was rerun into qa; all 3,612 predictions for that held heat remain exactly unchanged, while its recorded truth changes.',
  'Full mode retains the same evaluate function and replaces only the 20-iteration minimal override with the frozen 150-iteration HGB configuration. It adds the explicit all-key same-support C-only replay check against the preserved accepted ablation output at tolerance 1e-10.',
  'All candidates and both raw/full and declared sensitivity scoring states remain parallel. No tuning, test-winner selection or claimed causal/independent validation is implemented.',
 ],
 qa_rework_history=[dict(issue='The first QA launch had a compact conditional-expression spacing typo (else1/else241), caught at Python parsing before any execution or output directory creation.',
  resolution='QA syntax corrected; actual independent execution then passed. Author source/results were not changed.')],
 next_required='Full run may now execute the fixed F contract. Verify 155,868 gas prediction rows, 240 per-heat and 24 macro rows, source hashes, whole-heat supports, all same-support C-only replay curves and final report interpretation before F empirical P2 acceptance.',
 not_accepted=['Full ten-heat F outcomes','Any post-cutoff additional candidate','Final report','Overall P2'])
p=Q/'P1_F.json';assert not p.exists();p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(rec(p)),flush=True)
