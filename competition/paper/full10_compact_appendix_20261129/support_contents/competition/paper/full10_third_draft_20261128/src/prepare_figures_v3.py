"""Prepare display-only inputs from frozen results; never fit a model or draw.

Run from the project root with .venv/Scripts/python.exe -B.
--check verifies the saved input/output binding without rewriting files.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.io import loadmat, savemat
from scipy.integrate import cumulative_trapezoid

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
SRC = HERE / 'figure_inputs'
RESULTS = HERE / 'results'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check():
    record = json.loads((SRC / 'v3_preparation.json').read_text(encoding='utf-8'))
    assert record['script_sha256'] == sha(__file__), 'Preparation source changed'
    for entry in record['inputs'] + record['outputs']:
        p = ROOT / entry['path']
        assert p.is_file() and sha(p) == entry['sha256'], str(p)
    assert record['heats'] == 10 and record['complete_targets'] == 13589
    print(json.dumps({'status': 'PASS', 'checked_files': len(record['inputs']) + len(record['outputs']),
                      'model_fit': False, 'figure_drawing': False}))


def main():
    numbers = json.loads((HERE / 'evidence/paper_numbers.json').read_text(encoding='utf-8'))
    heats = [r['heat'] for r in sorted(numbers['data'], key=lambda r: r['attachment'])]
    attachment = {h: i + 1 for i, h in enumerate(heats)}
    inputs = [RESULTS / n for n in ['per_heat_metrics.csv', 'window_metrics.csv',
                                    'macro_metrics.csv', 'window_macro.csv', 'predictions.csv',
                                    'q1_resolution_by_heat.csv']]
    metrics = pd.read_csv(inputs[0]); windows = pd.read_csv(inputs[1])
    macro = pd.read_csv(inputs[2]); wmacro = pd.read_csv(inputs[3])
    differences, summaries = [], []
    for metric, frame, value, scale in [
        ('point_rmse', metrics, 'rmse', 1.),
        ('window30_rmse', windows[windows.window_s == 30], 'volume_rmse_m3', 1.),
        ('whole_volume_pp', metrics, 'volume_error', 100.),
    ]:
        for gas in ['CO2', 'CO']:
            z = frame[(frame.protocol == 'full') & (frame.gas == gas) &
                      frame.model.isin(['fusion', 'process'])].copy()
            assert not z.duplicated(['heat', 'model']).any()
            p = z.pivot(index='heat', columns='model', values=value).reindex(heats) * scale
            assert p.shape == (10, 2) and np.isfinite(p.to_numpy()).all()
            p['delta'] = p.fusion - p.process
            for heat, row in p.iterrows():
                differences.append(dict(metric=metric, gas=gas, heat=heat, attachment=attachment[heat],
                                        process=row.process, fusion=row.fusion, delta=row.delta))
            reference = wmacro if metric == 'window30_rmse' else macro
            selected = reference[(reference.protocol == 'full') & (reference.gas == gas)]
            if metric == 'window30_rmse': selected = selected[selected.window_s == 30]
            for model in ['fusion', 'process']:
                expected = float(selected.loc[selected.model == model, value].iloc[0]) * scale
                np.testing.assert_allclose(p[model].mean(), expected, rtol=2e-13, atol=2e-12)
            summaries.append(dict(metric=metric, gas=gas, mean_delta=float(p.delta.mean()),
                                  process_mean=float(p.process.mean()), fusion_mean=float(p.fusion.mean()),
                                  improved_heats=int((p.delta < 0).sum()), n_heats=10))
    pd.DataFrame(differences).to_csv(SRC / 'v3_metric_differences.csv', index=False)
    (SRC / 'v3_metric_summary.json').write_text(json.dumps(summaries, indent=2), encoding='utf-8')

    predictions = pd.read_csv(RESULTS / 'predictions.csv')
    selected = predictions[(predictions.protocol == 'full') & predictions.heat.isin([heats[0], heats[4]])]
    curves = []
    for (heat, gas), z in selected.groupby(['heat', 'gas'], sort=False):
        a = z[z.model == 'fusion'].sort_values('time_s')
        b = z[z.model == 'process'].sort_values('time_s')
        joined = a[['time_s', 'truth', 'prediction']].merge(
            b[['time_s', 'truth', 'prediction']], on='time_s', suffixes=('_fusion', '_process'),
            how='outer', validate='one_to_one', indicator=True)
        assert joined['_merge'].eq('both').all()
        joined = joined.sort_values('time_s')
        np.testing.assert_array_equal(joined.truth_fusion, joined.truth_process)
        t = joined.time_s.to_numpy(); y = joined.truth_fusion.to_numpy()
        assert len(t) > 60 and t[0] == 0 and np.allclose(np.diff(t), .5)
        result = pd.DataFrame(dict(heat=heat, gas=gas, attachment=attachment[heat], time_s=t,
                                   observed=y, fusion=joined.prediction_fusion.to_numpy(),
                                   process=joined.prediction_process.to_numpy()))
        for model in ['fusion', 'process']:
            integral = cumulative_trapezoid(result[model].to_numpy() - y, t, initial=0.)
            residual = np.full(len(t), np.nan)
            residual[60:] = integral[60:] - integral[:-60]
            result['error30_' + model] = residual
            expected = windows[(windows.protocol == 'full') & (windows.heat == heat) &
                               (windows.gas == gas) & (windows.model == model) & (windows.window_s == 30)]
            assert len(expected) == 1
            np.testing.assert_allclose(np.sqrt(np.mean(residual[60:] ** 2)),
                                       expected.volume_rmse_m3.iloc[0], rtol=2e-12, atol=2e-10)
        assert result[['error30_fusion', 'error30_process']].iloc[:60].isna().all().all()
        curves.append(result)
    pd.concat(curves, ignore_index=True).to_csv(SRC / 'v3_example_curves.csv', index=False)

    # Read only A3 from the accepted current raw-data index. No Excel reparse.
    index_path = ROOT / 'competition/data/derived/B_2026_updated_20261126/index.json'
    index = json.loads(index_path.read_text(encoding='utf-8'))
    item = next(r for r in index if r['heat'] == heats[2])
    raw_path = ROOT / item['path']; assert sha(raw_path) == item['sha256']
    with np.load(raw_path) as data:
        t = data['time_s'].copy(); w = data['wavelength_nm'].copy(); raw = data['intensity'].copy()
    legacy = ROOT / 'competition/research/b_deep5h_20261126/figure_inputs/phase1_raw_spectra.mat'
    d = loadmat(legacy, squeeze_me=True)
    event_t = float(d['flare_absolute_time_s']); event_i = int(np.argmin(abs(t - event_t)))
    np.testing.assert_array_equal(w, d['flare_w'])
    np.testing.assert_array_equal(raw[event_i], d['flare_event'])
    assert t[event_i] == event_t == 691. and np.all(np.diff(w) > 0)
    caps = raw == 65535
    rows = np.unique(np.r_[np.arange(0, len(t), 4), len(t)-1,
                           np.flatnonzero(abs(t-event_t) <= 10), np.flatnonzero(caps.any(axis=1))]).astype(int)
    cols = np.unique(np.r_[np.arange(0, len(w), 5), len(w)-1,
                           np.flatnonzero(((w >= 586) & (w <= 592)) | ((w >= 763) & (w <= 772)))]).astype(int)
    assert rows[0] == cols[0] == 0 and rows[-1] == len(t)-1 and cols[-1] == len(w)-1
    log_data = np.log10(raw[np.ix_(rows, cols)] + 1.)
    lower = np.floor(np.log10(raw + 1.).min()*4)/4
    upper = np.ceil(np.log10(raw + 1.).max()*4)/4
    cr, cc = np.where(caps)
    optical = {k: d[k] for k in ['flare_w', 'flare_event', 'flare_reference', 'flare_relative_t',
                                'flare_uv', 'flare_nir', 'flare_absolute_time_s']}
    optical.update(display_time_s=t[rows], display_wavelength_nm=w[cols], display_log_intensity=log_data,
                   native_time_s=t, native_wavelength_nm=w, display_row_index0=rows, display_col_index0=cols,
                   cap_time_s=t[cr], cap_wavelength_nm=w[cc], log_limits=np.array([lower, upper]),
                   display_description='Native nonuniform coordinates; stride4 in time/stride5 in wavelength, with endpoints, full event context, cap frames and Na/K windows retained.')
    savemat(SRC / 'v3_optical_overview.mat', optical, do_compression=True)
    inputs += [HERE/'evidence/paper_numbers.json', index_path, raw_path, legacy, SRC/'surfaces.mat', SRC/'onset_events.csv',
               SRC/'onset_sensitivity.csv', SRC/'clock_profiles.csv', SRC/'clock_choices.csv',
               SRC/'clock_paired.csv', SRC/'horizon_metrics.csv', SRC/'q1_ridge_by_heat.csv',
               SRC/'q1_consensus_injection_macro.csv',
               ROOT/'competition/research/b_deep5h_20261126/results/lowrank_blocks_v1/by_heat.csv']
    counts = pd.read_csv(RESULTS/'q1_resolution_by_heat.csv')
    assert counts.adopted.sum() == 46 and counts.boundary_adopted.sum() == 40
    outputs = [SRC / n for n in ['v3_metric_differences.csv', 'v3_metric_summary.json',
                                'v3_example_curves.csv', 'v3_optical_overview.mat']]
    def entry(p): return dict(path=str(p.relative_to(ROOT)), sha256=sha(p))
    record = dict(status='PASS_AUTHOR', heats=10, complete_targets=13589,
                  script_sha256=sha(__file__), model_fit=False, figure_drawing=False,
                  residual_definition='Integral of prediction minus observation over [v-30,v], stored at window end v; NaN for v<30 s.',
                  optical_grid='Explicit retained native coordinates, including final row/column. No equal-channel image relabeling.',
                  inputs=[entry(p) for p in inputs], outputs=[entry(p) for p in outputs], summaries=summaries)
    (SRC / 'v3_preparation.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    check()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--check', action='store_true')
    if parser.parse_args().check: check()
    else: main()
