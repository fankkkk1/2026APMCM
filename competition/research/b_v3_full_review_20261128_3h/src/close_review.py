"""Close the read-only review only after the requested three-hour window."""
from pathlib import Path
from datetime import datetime
import hashlib,json

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
contract_path=HERE/'review_contract.json'
contract=json.loads(contract_path.read_text(encoding='utf8'))
start=datetime.fromisoformat(contract['started_beijing'])
now=datetime.now(start.tzinfo)
minimum=datetime.fromisoformat(contract['minimum_finish_beijing'])
if now<minimum:
    raise RuntimeError('The requested three-hour review window has not elapsed; do not close or claim completion.')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


integrity=[]
for item in contract['authoritative_files']:
    path=ROOT/item['path'];actual=sha(path)
    assert actual==item['sha256'],str(path)
    integrity.append(dict(path=item['path'],sha256=actual,unchanged=True))

paper=ROOT/'competition/paper/full10_third_draft_20261128'
closure=json.loads((paper/'evidence/scientific_source_closure.json').read_text(encoding='utf8'))
public_source_checks=[]
for entry in closure['entries']:
    path=paper/entry['public'];actual=sha(path)
    assert actual==entry['sha256'],str(path)
    public_source_checks.append(dict(path=entry['public'],sha256=actual))
branch=json.loads((HERE/'checks/branch_recovery_contract.json').read_text(encoding='utf8'))
assert sha(paper/'results/predictions.csv')==branch['frozen_predictions_sha256']
assert sha(paper/'results/choices.json')==branch['frozen_choices_sha256']
native=json.loads((HERE/'checks/q1_saved_array_audit.json').read_text(encoding='utf8'))
for row in native['native']['rows']:
    assert sha(paper/'figure_inputs'/('continuous_spectrum_'+row['heat']+'.mat'))==row['mat_sha256']

required=['independent_numeric_summary.json','independent_review_pass1.json',
          'independent_review_pass2.json','english_argument_review.json',
          'final_report_quality_review.json','report_post_QC_delta.json',
          'q1_saved_array_audit.json','q1_ridge_independent_receipt.json',
          'remaining_q3_controls_receipt.json','pls_and_expert_score_receipt.json',
          'branch_recovery_contract.json','phase_alternative_contract.json',
          'safe_execution_map.json','oxygen_independent_solver.json',
          'events_and_execution_receipt.json','narrative_locator_correction.json']
checks=[]
for name in required:
    p=HERE/'checks'/name;r=json.loads(p.read_text(encoding='utf8'))
    state=r.get('status')
    if name=='events_and_execution_receipt.json':
        state=r['event']['status']
    assert str(state).startswith(('PASS','COMPLETE','STATIC')),name
    checks.append(dict(path=str(p.relative_to(HERE)),sha256=sha(p),status=state,
                       status_location='event.status' if name=='events_and_execution_receipt.json' else 'status'))
report=HERE/'第三版全文审阅与提升建议.md'
delta=json.loads((HERE/'checks/report_post_QC_delta.json').read_text(encoding='utf8'))
assert sha(report)==delta['clarified_report_sha256']
issues_path=HERE/'notes/issue_register_draft.json'
issues=json.loads(issues_path.read_text(encoding='utf8'))
issues.update(finalized_beijing=now.isoformat(),findings_are_provisional_until_cross_checked=False,
    review_state='COMPLETED_WITH_CLASSIFIED_FINDINGS',
    quality_control='Pass 1 and 2 check stated scientific judgments; the final report QC binds its own snapshot. Six later local clarifications have a separate exact-delta receipt. Not every optional suggestion is a confirmed paper defect.')
issues_path.write_text(json.dumps(issues,ensure_ascii=False,indent=2),encoding='utf8')

artifacts=[]
for path in sorted(HERE.rglob('*')):
    if not path.is_file() or '__pycache__' in path.parts:continue
    if path.name in ['final_review_receipt.json','review_contract.json','artifact_manifest.json']:continue
    artifacts.append(dict(path=str(path.relative_to(HERE)),bytes=path.stat().st_size,sha256=sha(path)))
manifest_path=HERE/'artifact_manifest.json'
manifest_path.write_text(json.dumps(dict(created_beijing=now.isoformat(),files=artifacts),ensure_ascii=False,indent=2),encoding='utf8')
receipt=dict(status='COMPLETE_READ_ONLY_REVIEW',started_beijing=start.isoformat(),
    minimum_finish_beijing=minimum.isoformat(),finished_beijing=now.isoformat(),
    elapsed_seconds=(now-start).total_seconds(),requested_window_elapsed=now>=minimum,
    paper_modified=False,fourth_draft_created=False,competition_figures_created=0,
    new_Q3_predictive_models_trained=0,
    fixed_Q1_ridge_numerical_replay_fits=150,fixed_oxygen_solver_diagnostic_runs=10,
    authoritative_integrity=integrity,checks=checks,
    frozen_public_source_files_checked=len(public_source_checks),
    public_source_integrity=public_source_checks,
    frozen_Q3_prediction_and_choice_hashes_unchanged=True,
    frozen_native_Q1_MAT_files_unchanged=10,
    report=dict(path=str(report.relative_to(ROOT)),sha256=sha(report)),
    issue_register_sha256=sha(issues_path),artifact_manifest_sha256=sha(manifest_path),
    timing_interpretation='Actual wall-clock review window. Numerical checks, source/literature reading, independent QC and report preparation have different durations; no claim of three hours of continuous CPU training or new independent industrial validation is made.',
    material_limitations=['The ten heats were repeatedly studied; this review supplies no independent new heat.',
        'Branch recovery is algebraic; independent QC did not execute the HGB trees.',
        'The independent oxygen solver diagnostic does not save its new coefficient vectors and is not an independent physical-flow validation.',
        'Sage full texts were inaccessible; deposited abstracts and metadata are distinguished from readable primary full texts.',
        'Fixed-path reproduction instructions require correction in a future authorized paper/code revision.',
        'Final submission, rule recency, control-sheet signatures and user-managed disclosures are not certified here.'])
(HERE/'checks/final_review_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
contract.update(status='complete',finished_beijing=now.isoformat(),elapsed_seconds=(now-start).total_seconds(),
                final_receipt='checks/final_review_receipt.json',report=str(report.relative_to(HERE)))
contract_path.write_text(json.dumps(contract,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(receipt,ensure_ascii=False,indent=2))
