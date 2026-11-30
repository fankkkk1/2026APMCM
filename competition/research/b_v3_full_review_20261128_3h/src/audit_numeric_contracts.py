"""Independent read-only checks of frozen paper numbers and saved functions.

No model is fitted and no competition figure is drawn. All new results stay in
this review directory; the third-draft manuscript and saved model are inputs.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

import numpy as np
import pandas as pd
from scipy.interpolate import BSpline, PPoly

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
PAPER = ROOT / 'competition/paper/full10_third_draft_20261128'
OUT = HERE / 'checks'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, x):
    def convert(v):
        if isinstance(v, np.generic): return v.item()
        if isinstance(v, np.ndarray): return v.tolist()
        raise TypeError(type(v).__name__)
    Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=2, default=convert), encoding='utf-8')


def raw_records():
    items = json.loads((ROOT / 'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf-8'))
    data = {}
    for e in items:
        p = ROOT / e['path']
        assert sha(p) == e['sha256']
        with np.load(p) as z:
            data[e['heat']] = {k: z[k].copy() for k in ['time_s', 'oxygen_m3', 'co2_m3_s', 'co_m3_s']}
        d = data[e['heat']]
        assert d['time_s'][0] == 0 and np.all(np.diff(d['time_s']) == .5)
    return data


def prediction_checks(data):
    pred = pd.read_csv(PAPER / 'results/predictions.csv')
    saved = pd.read_csv(PAPER / 'results/per_heat_metrics.csv')
    window = pd.read_csv(PAPER / 'results/window_metrics.csv')
    reports, summaries = [], []
    for key, g in pred.groupby(['protocol', 'heat', 'model', 'gas'], sort=True):
        g = g.sort_values('time_s')
        protocol, heat, model, gas = key
        t, y, p = [g[c].to_numpy() for c in ['time_s', 'truth', 'prediction']]
        assert len(t) == len(np.unique(t)) and np.all(np.diff(t) == .5)
        raw = data[heat]['co2_m3_s' if gas == 'CO2' else 'co_m3_s']
        index = np.rint(t / .5).astype(int)
        discrepancy = float(np.max(abs(y - raw[index])))
        assert discrepancy < 1e-12
        e = p - y
        integral = .25 * np.sum(e[:-1] + e[1:])
        volume = .25 * np.sum(y[:-1] + y[1:])
        got = dict(rmse=float(np.sqrt(np.dot(e, e) / len(e))),
                   r2=float(1 - np.dot(e, e) / np.sum((y - y.mean()) ** 2)),
                   volume_error=float(abs(integral) / volume))
        row = saved[(saved.protocol == protocol) & (saved.heat == heat) & (saved.model == model) & (saved.gas == gas)]
        assert len(row) == 1
        diffs = {k: abs(v - row[k].iloc[0]) for k, v in got.items()}
        assert max(diffs.values()) < 1e-11, (key, diffs)
        windows = {}
        for length in [10, 30, 60]:
            n = 2 * length
            # Each row is an interval area; an n-interval window has n+1 nodes.
            area = .25 * (e[:-1] + e[1:])
            cumulative = np.r_[0., np.cumsum(area)]
            totals = cumulative[n:] - cumulative[:-n]
            value = float(np.sqrt(np.mean(totals ** 2)))
            ref = window[(window.protocol == protocol) & (window.heat == heat) &
                         (window.model == model) & (window.gas == gas) & (window.window_s == length)]
            assert len(ref) == 1
            delta = abs(value - ref.volume_rmse_m3.iloc[0])
            assert delta < 1e-9, (key, length, delta)
            windows[str(length)] = dict(value=value, difference=delta, windows=len(totals))
        reports.append(dict(protocol=protocol, heat=heat, model=model, gas=gas,
                            raw_target_max_difference=discrepancy, metric_differences=diffs, windows=windows))
    full = saved[saved.protocol == 'full']
    influence = []
    for gas in ['CO2', 'CO']:
        z = full[(full.gas == gas) & full.model.isin(['fusion', 'process'])]
        a = z.pivot(index='heat', columns='model', values='rmse')
        a['delta'] = a.fusion - a.process
        values = a.delta.to_numpy()
        influence.append(dict(gas=gas, metric='point_rmse', unit='m3/s', mean=values.mean(),
            median=np.median(values), improving=int((values < 0).sum()), n=len(values),
            frozen_OOF_mean_without_one_heat_min=min(np.delete(values, i).mean() for i in range(len(values))),
            frozen_OOF_mean_without_one_heat_max=max(np.delete(values, i).mean() for i in range(len(values))),
            interpretation='Descriptive influence of already frozen OOF errors; not refitting, a new validation split, significance test or confidence interval.'))
    save(OUT / 'q3_independent_metrics.json', dict(status='PASS', checked_groups=len(reports), groups=reports, influence=influence))
    return dict(prediction_metric_groups=len(reports), max_error=max(max(r['metric_differences'].values()) for r in reports))


def oxygen_checks(data):
    base = ROOT / 'competition/logs/repro/b_full10_20261126/oxygen_replay_v1'
    diagnostics = pd.read_csv(base / 'diagnostics.csv')
    rows = []
    for heat, d in data.items():
        p = base / ('oxygen_spline_' + heat + '.npz')
        with np.load(p) as z:
            knots, coefficients, degree = z['knots'], z['coefficients'], int(z['degree'])
        row = diagnostics[diagnostics.heat == heat].iloc[0]
        t, C = d['time_s'], d['oxygen_m3']
        scale = max(.01, float(np.median(np.diff(C)[np.diff(C) > 0])))
        qscale = scale / .5
        beta = coefficients / qscale
        basis = BSpline(knots, np.eye(len(beta)), degree, axis=0, extrapolate=False)
        A = (basis.antiderivative()(t) - basis.antiderivative()(t[0])) / .5
        y = (C - C[0]) / scale
        r = A @ beta - y
        D = np.diff(np.eye(len(beta)), n=2, axis=0)
        delta, penalty = 1.345, float(row.penalty)
        rho = np.where(abs(r) <= delta, .5*r*r, delta*(abs(r) - .5*delta))
        gradient_data = A.T @ np.clip(r, -delta, delta) / len(t)
        gradient_reg = penalty * (D.T @ (D @ beta)) / len(D)
        gradient = gradient_data + gradient_reg
        projected = np.where(beta > 1e-8, gradient, np.minimum(gradient, 0.))
        q = BSpline(knots, coefficients, degree, extrapolate=False)
        primitive = q.antiderivative()
        fitted = C[0] + primitive(t) - primitive(t[0])
        assert coefficients.min() >= 0 and np.diff(fitted).min() >= -1e-10
        rows.append(dict(heat=heat, objective=float(rho.mean()+.5*penalty*np.mean((D@beta)**2)),
                         projected_KKT_gradient_max=float(np.max(abs(projected))),
                         data_gradient_max=float(np.max(abs(gradient_data))),
                         penalty_gradient_max=float(np.max(abs(gradient_reg))),
                         cumulative_RMSE_m3=float(np.sqrt(np.mean((fitted-C)**2))),
                         saved_RMSE_difference=float(abs(np.sqrt(np.mean((fitted-C)**2))-row.cumulative_fit_rmse_m3)),
                         minimum_coefficient=float(coefficients.min()),
                         minimum_q_dense=float(q(np.linspace(t[0],t[-1],10*len(t))).min()),
                         degree=degree, source_path=str(p.relative_to(ROOT)), source_sha256=sha(p)))
    assert max(r['saved_RMSE_difference'] for r in rows) < 1e-9
    save(OUT / 'q2_oxygen_objective_and_KKT.json', dict(status='PASS_REPRESENTATION_AND_SAVED_VALUES',
        note='Projected gradients are diagnostics of the stated convex finite-basis objective; no arbitrary new pass threshold or physical true-flow accuracy is asserted.', rows=rows))
    return dict(saved_oxygen_curves=len(rows), max_projected_gradient=max(r['projected_KKT_gradient_max'] for r in rows))


def gas_checks(data):
    base = ROOT / 'competition/logs/repro/b_full10_20261126/gas_offline_v1'
    signals = pd.read_csv(base / 'offline_signals.csv')
    rows = []
    for heat, d in data.items():
        for gas, key in [('CO2', 'co2_m3_s'), ('CO', 'co_m3_s')]:
            p = base / f'gas_spline_{heat}_{gas}.npz'
            with np.load(p) as z:
                s = BSpline(z['knots'], z['coefficients'], int(z['degree']), extrapolate=False)
            pp = PPoly.from_spline(s)
            area = 0.
            for j, (left, right) in enumerate(zip(pp.x[:-1], pp.x[1:])):
                a, b = max(float(left), float(d['time_s'][0])), min(float(right), float(d['time_s'][-1]))
                if a >= b: continue
                roots = np.roots(np.trim_zeros(pp.c[:, j], trim='f')) if np.any(pp.c[:, j]) else np.array([])
                roots = [left + float(r.real) for r in roots if abs(r.imag) < 1e-9 and a < left + r.real < b]
                pieces = sorted([a, b, *roots])
                for low, high in zip(pieces[:-1], pieces[1:]):
                    mid, half = (low+high)/2, (high-low)/2
                    nodes = [mid-half/np.sqrt(3), mid+half/np.sqrt(3)]
                    area += half * float(np.maximum(s(nodes), 0.).sum())
            got = signals[signals.heat == heat]['G_co2_m3' if gas == 'CO2' else 'G_co_m3'].iloc[-1]
            raw_area = .25 * np.sum(d[key][:-1] + d[key][1:])
            diff = abs(area-got)
            assert diff < 1e-7, (heat, gas, diff)
            rows.append(dict(heat=heat, gas=gas, independent_positive_integral_m3=area,
                saved_integral_difference_m3=diff, raw_trapezoid_volume_m3=raw_area,
                fit_minus_raw_volume_percent=100*(area-raw_area)/raw_area,
                method='Real polynomial roots plus two-point Gauss integration on each sign-constant cubic piece; independent of saved antiderivative.'))
    save(OUT / 'q2_independent_positive_integrals.json', dict(status='PASS', rows=rows,
        scope='Implementation consistency and recorded-flow integration; not an independent sensor calibration or material balance.'))
    return dict(gas_curves=len(rows), max_integral_difference_m3=max(r['saved_integral_difference_m3'] for r in rows))


def main():
    data = raw_records()
    reports = dict(created_utc=datetime.now(timezone.utc).isoformat(), sources_unchanged=True,
                   raw_rows=sum(len(d['time_s']) for d in data.values()), data_heats=len(data))
    reports['q3'] = prediction_checks(data)
    reports['oxygen'] = oxygen_checks(data)
    reports['gas'] = gas_checks(data)
    reports['status'] = 'PASS_WITH_STATED_SCOPE'
    save(OUT / 'independent_numeric_summary.json', reports)
    print(json.dumps(reports, ensure_ascii=False))


if __name__ == '__main__':
    main()
