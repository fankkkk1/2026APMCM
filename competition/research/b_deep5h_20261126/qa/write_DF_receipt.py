"""Bind completed D/F independent numeric checks without signing total P2."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2];D=Q/'DF_numeric_v1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):
 p=Path(p);return dict(path=str(p.relative_to(ROOT)).replace('\\','/'),sha256=sha(p))
checks=json.loads((D/'checks.json').read_text(encoding='utf8'));assert checks['status']=='PASS_COMPONENT'
hashes=json.loads((D/'input_hashes.json').read_text(encoding='utf8'))
for p,h in hashes.items():assert sha(ROOT/p)==h
r=dict(schema_version=1,record_type='independent_P2_completed_DF_numeric_component',status='PASS_COMPONENT',
 overall_P2_status='NOT_SIGNED',reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 scope='Completed ten-heat D and fixed F numerical/support/selection/aggregation component. No final report, clock figure, full inner refit scan or overall P2 accepted.',
 checks=rec(D/'checks.json'),bound_input_manifest=rec(D/'input_hashes.json'),bound_file_count=len(hashes),
 independent_script=rec(Q/'check_DF_full_numeric.py'),actual_exit_code=0,actual_seconds=checks['seconds'],
 required_gates=[rec(Q/n)for n in ['M1_deltaD.json','P1_deltaD.json','P1_deltaD_runner.json','M1_F.json','P1_F.json']],
 current_sources=[rec(S/'src'/n)for n in ['common.py','clock_hgb.py','run_clock_remaining.py','q3_time_baseline.py','summarize_second.py']],
 counts_and_D_interpretation=checks['D'],counts_F=checks['F'],direct_full_budget_probes=checks['direct_full_budget_probes'],
 confirmed=[
  'All 64,710 D and 155,868 F prediction rows have verified raw heat/time/gas truths, origin time/C, declared masks, finite values and max(0,p) clipping. All 120+240 per-heat and 12+24 macro metric rows independently recomputed. Pooled RMSE remains separate from equal-heat macro RMSE.',
  'An independently implemented raw-counter first-arrival generalized inverse reconstructs all 24×10,785 source times, the complete candidate support and receiver-time bracket availability. Counters were already nondecreasing, so the recorded envelope changes are zero. HGB/PLS receiver keys and truths coincide.',
  'All 240 saved candidate losses, lexicographic 1e-12 ties, 5% near-optimum sets, ten held/source partitions, three inner training/validation partitions and training-only ddof1 SD scales are checked. This checks selection arithmetic and source sets, not regeneration of all inner fitted losses.',
  'D selects the same interior (tau0=20 s,k=250 m3) point in all ten folds, with 6–11 candidates within 5% and 0/10 agreement with PLS choices. Stable predictive alignment within the fixed HGB response map is retained as a positive finding; it is not erased by physical-identification limitations.',
  'The actual pilot first-fold state686 curve contributes 2,336 gas rows once. The imported first fold is not a new independent replication, and state_process688 remains pilot-only.',
  'All 60 F fit-ledger rows have disjoint held/source heats and correct full/common training support. All 51,956 same-support C-only gas prediction rows reproduce the old accepted curve exactly and are treated as a replay control.',
  'Two F full-budget single-gas models and two D full-budget single-gas final models were independently fit directly with sklearn at 150 iterations. Every probe matches exactly. The two D probes use the separately P1-verified source-state builder plus the independently checked progress inverse/support.',
  'All 19 earlier ABC/E summary CSVs are byte-identical between phase2_summary_v2 and v3. Seven new clock aggregation CSVs independently checked, including paired errors, 240 trial profiles, choices, responder comparison and original PLS table.',
 ],
 qa_rework_history=[dict(issue='Initial QA launch contained compact conditional-expression spacing typos; Python rejected parsing before any script execution.',
  resolution='QA syntax corrected before the successful run. No author source/results changed and no numerical failure was hidden.')],
 not_reviewed=['Independent refit of every D inner candidate model','New untouched test data or physical calibration','Final clock figure and report embedding','Overall P2'])
p=Q/'P2_DF_numeric.json';assert not p.exists();p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(rec(p)),flush=True)
