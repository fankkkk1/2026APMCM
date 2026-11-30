"""Causal equal-heat tree and oxygen-progress reference fusion.

Run from the project root with .venv/Scripts/python.exe -B -u this_file.
Source-heat gas curves are historical observations. A target prefix never
requires target gas or its future endpoint. No drawing is performed here.
"""
from pathlib import Path
import hashlib
import json
import sys
import time

import joblib
import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid
from scipy.ndimage import gaussian_filter1d
from scipy.special import softmax
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'competition/src/b/full10'))
from refinement_common import HGB, load_heats
from refinement_featurebank import external93

OPTIONS = [(width, mode) for width in (40., 120.) for mode in ('C', 'CL')]


def prepare(heat, start=0.):
    optical = external93(heat)
    take = heat['time_s'] >= start
    return dict(t=heat['time_s'][take], y=heat['gas'][take],
                C=np.maximum.accumulate(heat['oxygen_m3'])[take],
                raw=heat['oxygen_m3'][take], b=optical[take, 89].astype(float),
                drop=optical[take, 91].astype(float),
                tree=np.column_stack([heat['oxygen_m3'][take] / 1000., optical[take, 88:92]]).astype(np.float32),
                oxy=(heat['oxygen_m3'][take, None] / 1000.).astype(np.float32))


def source_curve(source, width):
    grid = np.arange(0., 5. * np.ceil(source['C'].max() / 5.) + 10., 5.)
    cell = np.rint(source['C'] / 5.).astype(int)
    count = np.bincount(cell, minlength=len(grid)).astype(float)
    values = np.column_stack([source['y'], source['b'], source['drop']])
    totals = np.column_stack([np.bincount(cell, weights=col, minlength=len(grid)) for col in values.T])
    denominator = gaussian_filter1d(count, width / 5., mode='constant', truncate=5.)
    numerator = gaussian_filter1d(totals, width / 5., axis=0, mode='constant', truncate=5.)
    low, high = source['C'][[0, -1]]
    keep = (denominator > 1e-10) & (grid >= low - 5.) & (grid <= high + 5.)
    return dict(grid=grid[keep], values=numerator[keep] / denominator[keep, None], low=float(low), high=float(high))


def reference(curves, target, choice):
    width, mode = choice
    predictions, log_weights = [], []
    for bank in curves:
        curve = bank[width]
        value = np.column_stack([np.interp(target['C'], curve['grid'], col) for col in curve['values'].T])
        beyond = np.maximum.reduce([np.zeros_like(target['C']), curve['low'] - target['C'], target['C'] - curve['high']])
        distance = (beyond / 120.) ** 2
        if mode == 'CL':
            distance = distance + ((target['b'] - value[:, 2]) / .8) ** 2 + ((target['drop'] - value[:, 3]) / .8) ** 2
        predictions.append(value[:, :2])
        log_weights.append(-.5 * distance)
    weights = softmax(np.stack(log_weights), axis=0)
    return np.sum(np.stack(predictions) * weights[:, :, None], axis=0)


def fit_trees(data, sources, family):
    y = np.concatenate([data[s]['y'] for s in sources])
    x = np.concatenate([data[s][family] for s in sources])
    weights = np.concatenate([np.repeat(len(y) / (len(sources) * len(data[s]['y'])), len(data[s]['y'])) for s in sources])
    estimators = []
    for gas in range(2):
        model = HistGradientBoostingRegressor(**HGB)
        model.fit(x, y[:, gas], sample_weight=weights)
        estimators.append(model)
    return estimators


def tree_predict(models, x):
    return np.maximum(np.column_stack([model.predict(x) for model in models]), 0.)


def rmse(y, prediction):
    return np.sqrt(np.mean((prediction - y) ** 2, axis=0))


def select_reference(data, sources, banks, tree_cache):
    groups = np.concatenate([np.repeat(s, len(data[s]['y'])) for s in sources])
    errors = {choice: [] for choice in OPTIONS}
    baseline = []
    for train, valid in GroupKFold(3).split(groups, groups=groups):
        fitting = tuple(np.unique(groups[train]))
        validation = np.unique(groups[valid])
        key = (fitting, 'tree')
        if key not in tree_cache:
            tree_cache[key] = fit_trees(data, fitting, 'tree')
        for heat in validation:
            target = data[heat]
            baseline.append(rmse(target['y'], tree_predict(tree_cache[key], target['tree'])))
            for choice in OPTIONS:
                errors[choice].append(rmse(target['y'], reference([banks[s] for s in fitting], target, choice)))
    scale = np.mean(baseline, axis=0)
    if np.any(scale <= 0):
        raise ValueError('Reference selection requires positive responder errors.')
    profiles = {choice: float(np.mean(np.mean(errors[choice], axis=0) / scale)) for choice in OPTIONS}
    selected = {family: min([choice for choice in OPTIONS if family == 'CL' or choice[1] == 'C'], key=profiles.get)
                for family in ('C', 'CL')}
    return selected, profiles


def evaluate(heats, start=0., domains=False):
    data = {heat['heat']: prepare(heat, start) for heat in heats}
    names = sorted(data)
    banks = {name: {width: source_curve(data[name], width) for width in (40., 120.)} for name in names}
    protocols = [('full', tuple(s for s in names if s != held), [held]) for held in names] if not domains else [
        (a + '>' + b, tuple(s for s in names if s.startswith(a)), [s for s in names if s.startswith(b)])
        for a, b in [('6B', '6C'), ('6C', '6B')]]
    cache, rows, choices = {}, [], []
    for label, sources, tests in protocols:
        selected, profile = select_reference(data, sources, banks, cache)
        for family in ('tree', 'oxy'):
            key = (tuple(sources), family)
            if key not in cache:
                cache[key] = fit_trees(data, sources, family)
        choices.append(dict(protocol=label, sources=list(sources), tests=tests,
                            selected={k: list(v) for k, v in selected.items()},
                            profiles={str(k): v for k, v in profile.items()}))
        for held in tests:
            target = data[held]
            for family, feature in [('CL', 'tree'), ('C', 'oxy')]:
                tree = tree_predict(cache[tuple(sources), feature], target[feature])
                historical = reference([banks[s] for s in sources], target, selected[family])
                prediction = .5 * (tree + historical)
                for gas, gasname in enumerate(('CO2', 'CO')):
                    rows.append(pd.DataFrame(dict(protocol=label, heat=held, gas=gasname, time_s=target['t'],
                        truth=target['y'][:, gas], model='fusion' if family == 'CL' else 'process',
                        prediction=prediction[:, gas])))
    return pd.concat(rows, ignore_index=True), choices


def score(predictions):
    metrics, windows = [], []
    for keys, group in predictions.groupby(['protocol', 'heat', 'model', 'gas']):
        group = group.sort_values('time_s')
        t, y, p = (group[c].to_numpy() for c in ['time_s', 'truth', 'prediction'])
        error = p - y
        sse = np.sum(error ** 2)
        r2 = 1. - sse / np.sum((y - y.mean()) ** 2)
        volume = abs(np.trapezoid(error, t)) / np.trapezoid(y, t)
        metrics.append((*keys, np.sqrt(np.mean(error ** 2)), r2, volume))
        integral = cumulative_trapezoid(error, t, initial=0.)
        for seconds in (10, 30, 60):
            frames = 2 * seconds
            delta = integral[frames:] - integral[:-frames]
            windows.append((*keys, seconds, np.sqrt(np.mean(delta ** 2))))
    return (pd.DataFrame(metrics, columns='protocol heat model gas rmse r2 volume_error'.split()),
            pd.DataFrame(windows, columns='protocol heat model gas window_s volume_rmse_m3'.split()))


def fit_final(heats):
    data = {heat['heat']: prepare(heat) for heat in heats}
    names = tuple(sorted(data))
    banks = {s: {w: source_curve(data[s], w) for w in (40., 120.)} for s in names}
    selected, profiles = select_reference(data, names, banks, {})
    return dict(models=fit_trees(data, names, 'tree'), source_banks=[banks[s] for s in names],
                choice=selected['CL'], sources=names, profiles={str(k): v for k, v in profiles.items()})


def predict_heat(heat, bundle):
    optical = external93(heat)
    target = dict(C=np.maximum.accumulate(heat['oxygen_m3']), b=optical[:, 89].astype(float), drop=optical[:, 91].astype(float))
    x = np.column_stack([heat['oxygen_m3'] / 1000., optical[:, 88:92]]).astype(np.float32)
    return .5 * (tree_predict(bundle['models'], x) + reference(bundle['source_banks'], target, bundle['choice']))


def predict_spectrum_only(heat, legacy_bundle):
    optical = external93(heat)[:, 82:88]
    return tree_predict(legacy_bundle['models']['contrasts6'], optical)


def main():
    started = time.perf_counter()
    out = HERE / 'results'
    heats = load_heats()
    with threadpool_limits(limits=2):
        full, choices = evaluate(heats)
        transfer, transfer_choices = evaluate(heats, start=60., domains=True)
        combined = pd.concat([full, transfer], ignore_index=True)
        metrics, windows = score(combined)
        macros = metrics.groupby(['protocol', 'model', 'gas'])[['rmse', 'r2', 'volume_error']].mean().reset_index()
        expected = {('fusion', 'CO2'): 2.00428, ('fusion', 'CO'): 5.77666, ('process', 'CO2'): 2.19476, ('process', 'CO'): 6.05336}
        for (model, gas), value in expected.items():
            actual = macros.query('protocol == "full" and model == @model and gas == @gas').rmse.item()
            assert np.isclose(actual, value, atol=1e-4), (model, gas, actual, value)
        legacy = pd.read_csv(ROOT / 'competition/research/b_integrated_20261126/results/full_v1/predictions.csv')
        legacy = legacy.query('protocol == "full_H0" and model == "selected_fusion"').rename(columns={'target_time_s': 'time_s'})
        legacy['protocol'], legacy['model'] = 'full', 'v1_selected'
        legacy = legacy[full.columns]
        comparison = pd.concat([combined, legacy], ignore_index=True)
        all_metrics, all_windows = score(comparison)
        all_metrics.to_csv(out / 'per_heat_metrics.csv', index=False)
        all_metrics.groupby(['protocol', 'model', 'gas'])[['rmse', 'r2', 'volume_error']].mean().reset_index().to_csv(out / 'macro_metrics.csv', index=False)
        all_windows.to_csv(out / 'window_metrics.csv', index=False)
        all_windows.groupby(['protocol', 'model', 'gas', 'window_s']).volume_rmse_m3.mean().reset_index().to_csv(out / 'window_macro.csv', index=False)
        comparison.to_csv(out / 'predictions.csv', index=False)
        (out / 'choices.json').write_text(json.dumps(choices + transfer_choices, indent=2), encoding='utf8')
        final = fit_final(heats)
        joblib.dump(final, out / 'fusion_final.joblib')
        checks = []
        legacy_bundle = joblib.load(ROOT / 'competition/research/b_integrated_20261126/results/full_v1/new_heat_models.joblib')
        for heat in heats:
            raw = {k: heat[k] for k in ('time_s', 'wavelength_nm', 'intensity', 'oxygen_m3')}
            prediction = predict_heat(raw, final)
            pure_input = {k: v for k, v in raw.items() if k != 'oxygen_m3'}
            pure = predict_spectrum_only(pure_input, legacy_bundle)
            fulloptical = external93(raw)[:, 82:88]
            np.testing.assert_array_equal(pure, tree_predict(legacy_bundle['models']['contrasts6'], fulloptical))
            for n in (1, 5, 21, 101):
                prefix = {k: v if k == 'wavelength_nm' else v[:n] for k, v in raw.items()}
                np.testing.assert_array_equal(predict_heat(prefix, final), prediction[:n])
                prefix.pop('oxygen_m3')
                np.testing.assert_array_equal(predict_spectrum_only(prefix, legacy_bundle), pure[:n])
            checks.append(dict(heat=heat['heat'], frames=len(prediction), fusion_prefix_max_difference=0., optical_no_oxygen_max_difference=0.))
        (out / 'inference_checks.json').write_text(json.dumps(checks, indent=2), encoding='utf8')
    print(macros.round(6).to_string(index=False), flush=True)
    print('30 s volume RMSE', all_windows.query('protocol == "full" and window_s == 30').groupby(['model', 'gas']).volume_rmse_m3.mean().round(6).to_dict(), flush=True)
    report = dict(status='PASS', elapsed_s=time.perf_counter() - started, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), rows=13589,
                  independent_heats=10, final_reference_choice=list(final['choice']), limits='Developmental reused-heat evaluation; no independent new data.')
    (out / 'run.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
