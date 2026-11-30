"""Bind completed independent ABC/E numeric checks; never signs overall P2."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

QA = Path(__file__).resolve().parent
STAGE = QA.parent
ROOT = STAGE.parents[2]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def record(path):
    path = Path(path)
    return dict(path=str(path.relative_to(ROOT)).replace('\\', '/'), sha256=sha(path))


parts = [
    ('prediction', 'second_prediction_numeric_v1', 'check_second_predictions.py'),
    ('physics', 'second_physics_numeric_v1', 'check_second_physics.py'),
    ('signal', 'second_signal_numeric_v1', 'check_second_signals.py'),
    ('aggregation_prelabel', 'second_aggregation_prelabel_v2', 'check_second_aggregation.py'),
]
components = {}
union = {}
for label, folder, script in parts:
    directory = QA / folder
    checks = json.loads((directory/'checks.json').read_text(encoding='utf8'))
    assert checks['status'] == 'PASS_COMPONENT' and checks['overall_P2_status'] == 'NOT_SIGNED'
    inputs = json.loads((directory/'input_hashes.json').read_text(encoding='utf8'))
    for rel, value in inputs.items():
        assert sha(ROOT/rel) == value, ('drift', rel)
        if rel in union:
            assert union[rel] == value
        union[rel] = value
    components[label] = dict(checks=record(directory/'checks.json'),
        bound_input_manifest=record(directory/'input_hashes.json'), bound_file_count=len(inputs),
        independent_script=record(QA/script), actual_exit_code=0, actual_seconds=checks['seconds'])

source_expected = {
    'common.py':'1549ed2a842c1be457fe0cf051172db017fd679b15b04b478dbb73f013e4a79d',
    'q1_stress.py':'6aedd0f0b37f579b9857e6861d3478674aae7145a7094f0d3901c8645f59c4eb',
    'q2_diagnostics.py':'d37195f906aa22522a6ebaacc7de736eebc9b0e6b015faf207fb345dc2b83141',
    'q3_nested.py':'1ae3396ecbfffb8aeba53635d43fd19660e96e6eb4aa21f56b97529f56775fe5',
    'q3_ablation.py':'a8ee900fe3ca061017d76dfdb8571e29a8eb832a98f329e0646bac30a489f3c2',
    'q1_gain.py':'72fed9c2a6825baf6513f6c0c29f4a0fb87d1c92dd078d38c6b71b0f5e7a5d53',
    'q2_curvature.py':'1ac2b957b774cafaafc58f087015f110ff826fb82f37b205d419c055b370c679',
    'q3_representation.py':'015149d9d6f6e8cf9121fba14551edb239b45d6f39a5234d071398978775d5dc',
    'q1_lowrank.py':'0e006a7fe5cc0bc64af37e23bd6649431c5796993b1c7a9094d66e4e99150bfa',
    'audit_sample_clock.py':'2b4d06b98ad14da6e028697966e996dc895b02d8ffe9bafcbe29349a4cb8aeaf',
}
for name, expected in source_expected.items():
    assert sha(STAGE/'src'/name) == expected, name

old_manifest = ROOT/'competition/results/b_full10_20261126/delivery_manifest.json'
assert sha(old_manifest) == '8875e4d08dbfea0e4fdf21d50b1da884bcb31b0647c3c30d0158463067a220ee'
aggregate = json.loads((QA/'second_aggregation_prelabel_v2/checks.json').read_text(encoding='utf8'))
receipt = dict(
    schema_version=1, record_type='independent_P2_second_batch_ABCE_numeric_component_receipt',
    gate='P2_phase2_ABCE_numeric_component', status='PASS_COMPONENT', overall_P2_status='NOT_SIGNED',
    reviewer_task='/root/b_m1_review', reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
    scope='Completed second-batch ABC/E raw numerical, saved-selection, physical-objective and pure-aggregation component; historical prelabel scoring separately audited. Does not accept full D results, figures, final report/paper or overall P2. Author files were read only; reviewer writes are under qa.',
    severity_counts=dict(P0=0,P1=0,P2=0), findings=dict(P0=[],P1=[],P2=[]),
    components=components, combined_bound_file_count=len(union),
    relevant_current_source_hashes=source_expected,
    prior_receipts=[record(QA/name) for name in [
        'M1.json','P1.json','M1_delta2.json','P1_delta2.json','M1_deltaE.json','P1_deltaE.json',
        'P2_phase1_numeric.json']],
    accepted_old_delivery_manifest=record(old_manifest),
    completed_studies=['gain_compare_v1','gain_natural_v1','physical_curvature_v1','physical_gaps_v1',
        'representation_v1','wavelength_jitter_v1','lowrank_blocks_v1','sample_clock_v1'],
    counts=dict(prediction_rows=1684904, per_heat_prediction_metric_rows=2720,
        prediction_macro_rows=272, nested_representation_choices=60, prediction_fit_ledger_entries=1428,
        jitter_fit_records=40, gain_metric_rows=2720, gain_reference_windows=40,
        actual_gain_method_case_replays=24, natural_sparse_audit_rows=40,
        physical_coefficient_fits=240, original_objective_Gauss_KKT_checks=240,
        outer_gap_metric_rows=240, selected_outer_gap_fits_refitted=160,
        inner_physical_searches_refitted=2, inner_physical_candidate_fits_refitted=24,
        lowrank_metric_rows=10080, lowrank_hidden_prediction_score_rows=7200,
        lowrank_choices=720, lowrank_windows=40, lowrank_macro_rows=84,
        lowrank_actual_refit_cases=2, recorded_change_audit_rows=70, recorded_hold_runs=21666,
        summary_tables=19, summary_rows=4490, historical_prelabel_prediction_rows=14790,
        historical_prelabel_candidates=10, historical_prelabel_metric_rows=20),
    confirmed=[
        'All1,684,904 representation/jitter prediction rows have checked heat/gas/time/origin/C/truth/quality masks, finite raw and clipped values and exact max(0,raw) clipping;2,720 per-heat and272 equal-heat macro metric rows independently recomputed. Pooled RMSE is kept separately in QA artifacts.',
        'Sixty nested representation choices and1,428 fit-ledger entries satisfy saved losses/ties and training-source rules.446,004 representation matching rows and99,112 jitter delta0 matching rows agree with appropriate fixed/old predictors. This does not regenerate every inner fit.',
        'All40 jitter fit records train at delta0 and concatenate the five test deltas into one prediction call per gas. A real full-budget sklearn refit for held6B03205/contrast6 independently matches both gases and all five deltas.',
        'Forty original-reference gain windows cover680 perturbation cases and2,720 case/method metric rows. Full injected A and common Aeval=A intersect interior[30:-30] are distinguished; cap changes are excluded; off-injection counts exclude fullA. Masks, patches, recall/error/count metrics are reconstructed and24 representative method-case rule runs actually replayed.',
        'All40 natural repair rows are reconstructed from sparse repair indices and raw spectra, including caps, counts/fractions, candidate Na/K-band counts and alterationL2. These are algorithm alterations, not observed noise labels or false-positive rates.',
        'All240 physical coefficient fits reconstruct q/C and metrics. Independent6-pointGauss curvature, original Huber objective and projected gradient agree; nonnegative coefficients/q and monotone fittedC checked. All160 selected outer gap fits and24 inner candidate fits across two inner searches actually refit and match.',
        'All720 lowrank selections and10,080 metric rows are checked over40windows×18blocks with all candidates preserved.7,200 lowrank fixed/nested hidden-prediction score rows independently recomputed;2,880 linear/PCHIP baseline rows match the already-reviewed first-batch table. Two cases actually refit and outer-hidden-value mutation leaves choice/prediction unchanged.',
        'Lowrank inner indices/losses/ties follow the saved observed-only protocol, no outer-hidden values enter fit/selection, and final refit restores inner observations. The raw uncentered SVD projection dimension does not imply the complete repaired matrix has that exact rank, exact missing-block recovery or uniquely identifiable clean truth.',
        'All70 recorded-change rows and21,666 hold runs regenerated directly from observations; change counts, run histograms, same-frame/half-second coincidence and Jaccard checked. Equal recorded readings do not establish hardware refresh, acquisition independence, synchronization or physical delay.',
        'All19 phase2_summary_v2 tables with4,490 rows independently rebuilt. Equal-heat aggregation, same-support paired oxygen reference, window-then-heat gain means, mean of casewise recovery ratios, physical envelopes and lowrank choice counts agree. D is explicitly pending in this snapshot and has no invented output.',
        'The historical prelabel CSV retains all10 candidates and its originale56a2c34…hash; all14,790 rows/20scores, clipping and cumulative integrals independently checked. Scoring source contains no estimator fitting/selection. Local QC/freeze records precede replacement-label capture. This is limited one-heat prelabel evidence, separate from new ten-heat developmental results.',
        'Accepted old delivery manifest remains byte-identical; no authoritative author source/result/report was edited.'
    ],
    selected_numeric_boundaries=dict(
        physical_projected_gradient_max=0.0009547796280383861,
        physical_projected_gradient_median=5.465072913516302e-06,
        maximum_continuous_minus_native_grid_peak_m3_s=0.24992491689070917,
        largest_recorded_lowrank_projection_identity_error=1.4988472685217857e-09,
        native_peak_scope='q_max is the maximum on the saved native0.5s grid, not the exact continuous spline supremum.',
        solver_scope='Objective-change IRLS stopping and projected-gradient agreement do not establish exact KKT/global optimality or physical instantaneous-flow truth.',
        old_new_physics_selection='Old9candidate grid/2%near-optimal smoother preference versus new24candidate grid/per-spacing eta with1e-12ties; comparison does not isolate penalty choice alone.',
        gain_ratio_scope='Summary ratio is a mean of casewise RMSE_recovery/RMSE_unprocessed, not a ratio of aggregate RMSE means.',
        historical_prelabel=aggregate['prelabel']),
    qa_rework_history=[dict(directory='qa/second_aggregation_prelabel_v1',
        issue='Reviewer provenance lookup inspected only top-level lists, while the earlier accepted blind-table hash lives in a nested dictionary.',
        resolution='Recursive read-only provenance lookup used in v2; all19tables had already passed. Author data/results unchanged; partialv1 preserved.')],
    not_reviewed=[
        'Full clock_hgb_full_v1 D outcomes, final D summary tables or D scientific claims',
        'Every learned inner fit and full outer model scan independently refitted',
        'MATLAB figure exports, grayscale/color readability or final manuscript size',
        'Final report/paper tables, claims and formula rendering',
        'Untouched future-heat generalization, true-noise recovery, physical flow peaks or hardware synchronization',
        'Overall P2'],
    next_required='Combine first/second numerical components with actual D outcomes, final report and actual MATLAB figure/claim review before signing overallP2. Preserve historical one-heat prelabel nuance, macro/pooled distinctions, common-support budgets and physical/recorded-change boundaries.')
target = QA/'P2_phase2_numeric.json'
assert not target.exists()
target.write_text(json.dumps(receipt, ensure_ascii=False, indent=2),encoding='utf8')
print(json.dumps(record(target),ensure_ascii=False),flush=True)
