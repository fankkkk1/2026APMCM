"""Independent saved-table aggregation and historical frozen-prediction audit.

Writes only reviewer artifacts. Does not fit author models or draw figures.
"""
from pathlib import Path
from datetime import datetime, timezone
import ast
import hashlib
import json
import time
import numpy as np
import pandas as pd

QA = Path(__file__).resolve().parent
STAGE = QA.parent
ROOT = STAGE.parents[2]
R = STAGE / 'results'
SUMMARY = R / 'phase2_summary_v2'
OUT = QA / 'second_aggregation_prelabel_v2'
OUT.mkdir(exist_ok=False)
START = time.perf_counter()
INPUTS = {}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bind(path):
    path = Path(path)
    INPUTS[str(path.relative_to(ROOT))] = sha(path)
    return path


def js(path):
    return json.loads(bind(path).read_text(encoding='utf8'))


def csv(study, name):
    return pd.read_csv(bind(R / study / name), float_precision='round_trip')


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf8')


verified_manifests = []
for folder in ['second_prediction_numeric_v1', 'second_physics_numeric_v1', 'second_signal_numeric_v1']:
    checks = js(QA / folder / 'checks.json')
    assert checks['status'] == 'PASS_COMPONENT' and checks['overall_P2_status'] == 'NOT_SIGNED'
    records = js(QA / folder / 'input_hashes.json')
    for rel, expected in records.items():
        p = bind(ROOT / rel)
        assert sha(p) == expected, (folder, rel, 'input drift')
    verified_manifests.append({'directory': folder, 'files': len(records)})

run = js(SUMMARY / 'run.json')
assert run['status'] == 'complete'
assert run['study_status']['clock_hgb_full_v1'] == 'pending_or_running'
assert not list(SUMMARY.glob('clock_*.csv'))
assert sha(bind(SUMMARY / 'executed_sources/summarize_second.py')) == run['source_sha256']
for row in run['inputs']:
    assert sha(bind(ROOT / row['path'])) == row['sha256'], row

EXPECTED = {}
rep = csv('representation_v1', 'per_heat_metrics.csv')
EXPECTED['representation_macro.csv'] = csv('representation_v1', 'macro_metrics.csv')
id_cols = ['study', 'horizon_s', 'evaluation', 'heat', 'gas']
reference = {
    tuple(row[k] for k in id_cols): row
    for row in rep.to_dict('records')
    if row['kind'] == 'fixed' and row['model'] == 'oxygen'
}
assert len(reference) == 120
paired = []
for row in rep.to_dict('records'):
    ref = reference[tuple(row[k] for k in id_cols)]
    assert row['rmse'] >= 0 and ref['rmse'] > 0
    paired.append(dict(row, rmse_oxygen=ref['rmse'],
        absolute_relative_volume_error_oxygen=ref['absolute_relative_volume_error'],
        delta_rmse=row['rmse']-ref['rmse'],
        relative_rmse_change=row['rmse']/ref['rmse']-1,
        delta_volume_error=row['absolute_relative_volume_error']-ref['absolute_relative_volume_error']))
paired = pd.DataFrame(paired)
EXPECTED['representation_paired_by_heat.csv'] = paired
rows = []
keys = ['kind', 'model', 'horizon_s', 'evaluation', 'gas']
for key, g in paired.groupby(keys, sort=True):
    assert len(g) == 10 and g.heat.nunique() == 10
    delta = g.delta_rmse.to_numpy()
    rows.append(dict(zip(keys, key)) | dict(mean_rmse_change=float(delta.mean()),
        improved_heat_count=int(np.count_nonzero(delta < 0)),
        worse_heat_count=int(np.count_nonzero(delta > 0)),
        mean_volume_error_change=float(g.delta_volume_error.mean()),
        largest_worsening=float(delta.max()), largest_improvement=float(delta.min())))
EXPECTED['representation_paired_macro.csv'] = pd.DataFrame(rows)
repchoices = js(R / 'representation_v1/choices.json')
choices = pd.DataFrame([dict(held=c['held'], horizon_s=c['horizon_s'], budget=c['budget'],
    gas=gas, selected=c['selected_CO2_CO'][j]) for c in repchoices for j, gas in enumerate(['CO2', 'CO'])])
assert len(choices) == 120
EXPECTED['representation_choices.csv'] = choices
EXPECTED['representation_choice_counts.csv'] = choices.groupby(['budget', 'horizon_s', 'gas', 'selected']).size().rename('size').reset_index()

jitter = csv('wavelength_jitter_v1', 'macro_metrics.csv')
nominal = {tuple(c[k] for k in ['model', 'evaluation', 'gas']): c
    for c in jitter.to_dict('records') if c['delta_nm'] == 0}
rows = []
for row in jitter.to_dict('records'):
    ref = nominal[tuple(row[k] for k in ['model', 'evaluation', 'gas'])]
    assert ref['rmse'] > 0
    rows.append(dict(row, rmse_nominal=ref['rmse'], volume_error_nominal=ref['volume_error'],
        relative_rmse_change=row['rmse']/ref['rmse']-1))
EXPECTED['jitter_macro_relative.csv'] = pd.DataFrame(rows)

gain = csv('gain_compare_v1', 'matched_cases.csv')
assert (gain.rmse_unprocessed > 0).all()
gain['recovery_rmse_ratio'] = gain.rmse_recovery/gain.rmse_unprocessed
cols = ['repair_recall', 'incremental_recall', 'raw_threshold_recall', 'off_injection_new_repairs',
        'rmse_recovery', 'rmse_unprocessed', 'relative_l2', 'recovery_rmse_ratio']
gainby = gain.groupby(['heat', 'case', 'method'], as_index=False)[cols].mean()
assert gain.groupby(['heat', 'case', 'method']).size().eq(4).all()
EXPECTED['gain_by_heat.csv'] = gainby
EXPECTED['gain_macro.csv'] = gainby.groupby(['case', 'method'], as_index=False)[cols].mean()
assert gainby.groupby(['case', 'method']).heat.nunique().eq(10).all()
EXPECTED['gain_total_support.csv'] = pd.DataFrame([dict(method=method, cases=len(g),
    injected_scored=int(g.scored_injected.sum()), additional_repairs=int(g.off_injection_new_repairs.sum()))
    for method, g in gain.groupby('method')])

natural = csv('gain_natural_v1', 'natural_repair_audit.csv')
EXPECTED['natural_gain_by_heat.csv'] = natural
EXPECTED['natural_gain_totals.csv'] = pd.DataFrame([dict(method=method,
    nodes=int(g.nodes.sum()), repairs=int(g.repairs.sum()), cap_changed=int(g.cap_changed.sum()),
    repairs_in_candidate_NaK_bands=int(g.repairs_in_candidate_NaK_bands.sum()),
    min_fraction=float(g.fraction.min()), max_fraction=float(g.fraction.max()),
    mean_alteration_l2_fraction=float(g.alteration_l2_fraction.mean())) for method, g in natural.groupby('method')])

phys = csv('physical_curvature_v1', 'metrics.csv')
rows = []
for heat, g in phys.groupby('heat'):
    assert len(g) == 24
    rows.append(dict(heat=heat, C_rmse_min=g.C_rmse_m3.min(), C_rmse_max=g.C_rmse_m3.max(),
        qmax_min=g.q_max.min(), qmax_max=g.q_max.max(), qp99_min=g.q_p99.min(), qp99_max=g.q_p99.max(),
        gradient_max=g.projected_gradient_max.max(), iterations_max=g.iterations.max()))
EXPECTED['physical_curvature_heat_envelope.csv'] = pd.DataFrame(rows)
rows = []
for (heat, eta), g in phys.groupby(['heat', 'eta']):
    assert len(g) == 4 and g.q_max.min() > 0
    rows.append(dict(heat=heat, eta=eta, qmax_min=g.q_max.min(), qmax_max=g.q_max.max(),
        C_rmse_min=g.C_rmse_m3.min(), C_rmse_max=g.C_rmse_m3.max(),
        qmax_relative_range=g.q_max.max()/g.q_max.min()-1))
EXPECTED['physical_curvature_knot_ranges.csv'] = pd.DataFrame(rows)
gaps = csv('physical_gaps_v1', 'gap_metrics.csv')
gapby = gaps.groupby(['heat', 'model', 'spacing_s'], dropna=False, as_index=False).rmse_m3.mean()
assert gaps.groupby(['heat', 'model', 'spacing_s'], dropna=False).size().eq(4).all()
EXPECTED['physical_gaps_by_heat.csv'] = gapby
rows = []
for (model, spacing), g in gapby.groupby(['model', 'spacing_s'], dropna=False):
    assert len(g) == 10 and g.heat.nunique() == 10
    rows.append(dict(model=model, spacing_s=spacing, rmse_m3=g.rmse_m3.mean(),
        worst_heat_rmse_m3=g.rmse_m3.max(), heats=g.heat.nunique()))
EXPECTED['physical_gaps_macro.csv'] = pd.DataFrame(rows)

for name in ['macro_metrics.csv', 'by_heat.csv']:
    EXPECTED['lowrank_' + name] = csv('lowrank_blocks_v1', name)
lowchoices = js(R / 'lowrank_blocks_v1/choices.json')
low = pd.DataFrame([{k: c[k] for k in ['heat', 'window', 'axis', 'size', 'location', 'selected_rank']} for c in lowchoices])
EXPECTED['lowrank_choice_counts.csv'] = low.groupby(['axis', 'size', 'selected_rank']).size().rename('cases').reset_index()
EXPECTED['sample_clock_description.csv'] = csv('sample_clock_v1', 'recorded_change_audit.csv')

table_checks = []
for name, expected in EXPECTED.items():
    actual = pd.read_csv(bind(SUMMARY / name), float_precision='round_trip')
    assert set(actual.columns) == set(expected.columns), (name, list(actual), list(expected))
    expected = expected[actual.columns].copy()
    # Every table has a unique full row; sort by every column to compare sets and multiplicities.
    sortcols = list(actual.columns)
    aa = actual.sort_values(sortcols, na_position='last').reset_index(drop=True)
    ee = expected.sort_values(sortcols, na_position='last').reset_index(drop=True)
    pd.testing.assert_frame_equal(aa, ee, check_dtype=False, check_exact=False, rtol=1e-10, atol=1e-9)
    ee.to_csv(OUT / name, index=False)
    table_checks.append(dict(table=name, rows=len(actual), columns=len(actual.columns)))
assert len(EXPECTED) == len(list(SUMMARY.glob('*.csv'))) == 19

# Historical one-heat scoring: no current fitting or selection is performed.
oldroot = ROOT / 'competition/results/b_refinement_20261126'
source = bind(oldroot / 'blind_6B03205_all_candidates.csv')
metadata = js(oldroot / 'blind_candidates_metadata.json')
frozen = js(ROOT / 'competition/logs/repro/b_full10_20261126/frozen_prelabel_check.json')
truthpath = bind(ROOT / frozen['truth_source'])
assert sha(source) == metadata['sha256'] == frozen['prediction_sha256'] == 'e56a2c344442f3f3c401c0a8773849f28a2597f81d9cbe186dd25a0ebd153000'
assert sha(truthpath) == frozen['truth_sha256'] == 'fff99e824e9e822666a7b959d58d95454e82e01e49f0c313d199a770f1c6ba06'
assert frozen['refit_performed'] is False and frozen['feature_selection_performed'] is False
scriptpath = bind(ROOT / 'competition/src/b/full10_frozen_check.py')
assert sha(scriptpath) == frozen['script_sha256']
tree = ast.parse(scriptpath.read_text(encoding='utf8'))
assert not [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    and node.func.attr in ['fit', 'fit_transform', 'fit_predict', 'partial_fit', 'minimize', 'least_squares']]
history = js(ROOT / 'competition/logs/repro/b_refinement_20261126_1011/refinement_manifest.json')
priorreview = js(ROOT / 'competition/logs/repro/b_refinement_20261126_1011/qa/M1_final_v7.json')
update = js(ROOT / 'competition/logs/repro/b_full10_20261126/input_update_audit.json')
def dictionaries(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from dictionaries(child)
    elif isinstance(value, list):
        for child in value:
            yield from dictionaries(child)


history_entries = list(dictionaries(history))
histpred = [r for r in history_entries if r.get('path', '').replace('\\', '/') == str(source.relative_to(ROOT)).replace('\\', '/')]
assert len(histpred) == 1 and histpred[0]['sha256'] == sha(source)
review_entries = list(dictionaries(priorreview))
reviewpred = [r for r in review_entries if r.get('path', '').replace('\\', '/') == str(source.relative_to(ROOT)).replace('\\', '/')]
assert len(reviewpred) == 1 and reviewpred[0]['sha256'] == sha(source)
assert datetime.fromisoformat(priorreview['reviewed_at_utc']) < datetime.fromisoformat(history['frozen_at']) < datetime.fromisoformat(update['captured_at'])
pred = pd.read_csv(source, float_precision='round_trip')
assert len(pred) == metadata['rows'] == 14790 and pred.candidate_id.nunique() == metadata['candidates'] == 10
assert not any('true' in c or 'truth' in c for c in pred.columns)
assert pred.heat.eq('6B03205').all() and pred.horizon_s.eq(0).all()
assert np.isfinite(pred.select_dtypes(include='number')).all().all()
with np.load(truthpath) as z:
    t = z['time_s'].copy()
    true = np.column_stack([z['co2_m3_s'], z['co_m3_s']])
rows = []
for candidate, g in pred.groupby('candidate_id', sort=True):
    g = g.sort_values('Sequence')
    assert len(g) == 1479 and np.array_equal(g.Sequence, np.arange(1, len(t)+1))
    assert np.array_equal(g.target_time_s, t) and np.array_equal(g.origin_time_s, t)
    raw = g[['co2_pred_raw', 'co_pred_raw']].to_numpy()
    fitted = g[['co2_pred', 'co_pred']].to_numpy()
    assert np.array_equal(fitted, np.maximum(raw, 0))
    integrated = np.vstack([np.zeros(2), np.cumsum((fitted[:-1]+fitted[1:])*np.diff(t)[:, None]/2, axis=0)])
    np.testing.assert_allclose(g[['G_co2_m3', 'G_co_m3']], integrated, rtol=1e-13, atol=1e-10)
    for j, gas in enumerate(['CO2', 'CO']):
        error = fitted[:, j]-true[:, j]
        obsvol = float(np.sum(np.diff(t)*(true[:-1, j]+true[1:, j])/2))
        predvol = float(integrated[-1, j])
        centered = true[:, j]-true[:, j].mean()
        rows.append(dict(candidate_id=candidate, gas=gas, n=len(t),
            rmse=float(np.sqrt(error@error/len(t))), mae=float(np.abs(error).sum()/len(t)),
            r2=float(1-error@error/(centered@centered)), observed_window_volume_m3=obsvol,
            predicted_window_volume_m3=predvol, absolute_relative_volume_error=abs(predvol-obsvol)/obsvol))
metrics = pd.DataFrame(rows)
assert len(metrics) == 20
all_diffs = []
for dest in [ROOT/'competition/results/b_full10_20261126/prelabel_frozen_prediction_validation.csv',
             ROOT/'competition/logs/repro/b_full10_20261126/frozen_prelabel_scores.csv']:
    actual = pd.read_csv(bind(dest), float_precision='round_trip').sort_values(['candidate_id', 'gas']).reset_index(drop=True)
    expected = metrics.sort_values(['candidate_id', 'gas']).reset_index(drop=True)[actual.columns]
    pd.testing.assert_frame_equal(actual, expected, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-9)
    numbers = actual.select_dtypes('number').columns
    all_diffs.append(float(np.max(np.abs(actual[numbers].to_numpy()-expected[numbers].to_numpy()))))
metrics.to_csv(OUT / 'prelabel_metrics_recomputed.csv', index=False)

for rel, expected in INPUTS.items():
    assert sha(ROOT/rel) == expected, ('postcheck drift', rel)
save('input_hashes.json', INPUTS)
result = dict(status='PASS_COMPONENT', overall_P2_status='NOT_SIGNED', seconds=time.perf_counter()-START,
    verified_component_manifests=verified_manifests, bound_files=len(INPUTS), summary_directory=str(SUMMARY.relative_to(ROOT)),
    summary_tables=table_checks, summary_tables_count=19, summary_rows=sum(r['rows'] for r in table_checks),
    optional_D_status='pending_or_running at phase2_summary_v2 snapshot; no D results inferred',
    aggregation_boundaries=['Equal-heat means are distinct from pooled RMSE.',
        'Gain recovery ratio is mean of casewise ratios after window-then-heat aggregation, not ratio of mean RMSE.',
        'Paired representation reference uses the same study, H, evaluation, heat and gas.',
        'Physical q_max refers to native 0.5s grid; lowrank rank remains projection dimension.',
        'Recorded change times do not identify acquisition refresh rate or hardware synchronization.'],
    prelabel=dict(status='PASS', candidates=10, prediction_rows=14790, score_rows=20,
        maximum_metric_absolute_difference=max(all_diffs), refit_performed=False, all_candidates_preserved=True,
        prediction_sha256=sha(source), truth_sha256=sha(truthpath),
        old_QA_reviewed_at_utc=priorreview['reviewed_at_utc'], old_manifest_frozen_at=history['frozen_at'],
        replacement_capture_at_utc=update['captured_at'],
        provenance_scope='Consistent local recorded provenance with pre-reveal frozen hash; not an externally notarized timestamp.',
        scientific_scope='Limited one-heat historical prelabel evidence, scored after reveal without refit. No new untouched final test set; newly developed methods use ten heats for development and have no new blind test here.'),
    scope='Pure completed ABC/E aggregation and historical prelabel numerical/provenance component. No D full result, report claims, figures or overall P2 accepted.')
save('checks.json', result)
print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
