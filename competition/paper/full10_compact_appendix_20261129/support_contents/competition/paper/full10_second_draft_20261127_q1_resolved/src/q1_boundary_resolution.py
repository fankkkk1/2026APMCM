"""Resolve boundary repair actions with a same-grid wavelength-consensus veto.

Only proposed repairs in the first or last 15 native frames are reconsidered.
The two diagnostics share wavelength context and are not independent tests.
The recorded value is retained when both diagnostics are at least as close
to it as to the temporal replacement, using absolute log1p distance.
"""
from pathlib import Path
import hashlib
import json
import sys
import time

import numpy as np
import pandas as pd
from scipy.io import savemat
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
DEEP = ROOT / 'competition/research/b_deep5h_20261126'
sys.path.insert(0, str(DEEP / 'src'))
from common import load_heats
from q1_gain import rolling_stats, _nan_median


class ContextCheck:
    def __init__(self, heats):
        self.heats = {h['heat']: h for h in heats}
        self.cache = {}

    @staticmethod
    def inputs(raw, wave, left, right):
        coordinates = np.array([max(0, left - 4), left - 2, left - 1,
                                right + 1, right + 2, min(len(wave) - 1, right + 4)])
        if left < 2 or right + 2 >= len(wave):
            raise ValueError('Context check requires two observed channels on each side.')
        lo, hi = raw[:, left - 1].astype(float), raw[:, right + 1].astype(float)
        fraction = (wave[left:right + 1] - wave[left - 1]) / (wave[right + 1] - wave[left - 1])
        bridge = lo[:, None] * (1. - fraction) + hi[:, None] * fraction
        return np.log1p(raw[:, coordinates]), bridge

    def fit(self, target, left, right):
        key = (target, left, right)
        if key not in self.cache:
            x, y, weights = [], [], []
            for name, h in self.heats.items():
                if name == target or name[:2] != target[:2]:
                    continue
                features, bridge = self.inputs(h['intensity'], h['wavelength_nm'], left, right)
                x.append(features)
                y.append(np.log1p(h['intensity'][:, left:right + 1]) - np.log1p(bridge))
                weights.append(np.repeat(1. / len(features), len(features)))
            x, y, weights = np.concatenate(x), np.concatenate(y), np.concatenate(weights)
            weights /= weights.sum()
            center = weights @ x
            scale = np.maximum(np.sqrt(weights @ (x - center) ** 2), 1e-8)
            a = (x - center) / scale
            intercept = weights @ y
            coefficient = np.linalg.solve(a.T @ (weights[:, None] * a) + .01 * np.eye(a.shape[1]),
                                          a.T @ (weights[:, None] * (y - intercept)))
            self.cache[key] = center, scale, intercept, coefficient
        return self.cache[key]

    def apply(self, target, raw, wave, mask, replacement, boundary_rows):
        adopted = mask.copy()
        ledger = []
        for row in np.flatnonzero(boundary_rows & mask.any(axis=1)):
            candidates = set(np.flatnonzero(mask[row]))
            for channel in sorted(candidates):
                left = right = int(channel)
                while left - 1 in candidates:
                    left -= 1
                while right + 1 in candidates:
                    right += 1
                center, scale, intercept, coefficient = self.fit(target, left, right)
                features, bridge = self.inputs(raw[row:row + 1], wave, left, right)
                j = channel - left
                local = float(np.log1p(bridge[0, j]))
                prediction = float(local + intercept[j] + ((features[0] - center) / scale @ coefficient)[j])
                observed = float(np.log1p(raw[row, channel]))
                proposed = float(np.log1p(replacement[row, channel]))
                local_margin = abs(proposed - local) - abs(observed - local)
                ridge_margin = abs(proposed - prediction) - abs(observed - prediction)
                veto = local_margin >= 0. and ridge_margin >= 0.
                if veto:
                    adopted[row, channel] = False
                ledger.append((int(row), int(channel), float(raw[row, channel]), float(replacement[row, channel]),
                               float(np.expm1(local)), float(np.expm1(prediction)),
                               local_margin, ridge_margin, bool(veto)))
        assert not np.any(adopted & ~mask)
        return adopted, ledger


def propose(raw):
    cap = raw == 65535
    log = np.log1p(raw)
    masked = log.copy()
    masked[cap] = np.nan
    reference, _, ref_valid = rolling_stats(masked, 31, 0)
    gain, gain_valid = _nan_median(np.where(~cap & ref_valid, log - reference, np.nan))
    gain = np.where(gain_valid, gain, 0.)
    residual = log - gain[:, None]
    residual[cap] = np.nan
    wm, wd, wv = rolling_stats(residual, 7, 1)
    tm, td, tv = rolling_stats(residual, 31, 0)
    zw = np.where(wv & ~cap, (residual - wm) / np.maximum(1.4826 * wd, .005), 0.)
    zt = np.where(tv & ~cap, (residual - tm) / np.maximum(1.4826 * td, .005), 0.)
    pad = np.pad(zt, ((0, 0), (2, 2)))
    support = np.zeros(raw.shape, np.uint8)
    for shift in [-2, -1, 1, 2]:
        neighbor = pad[:, 2 + shift:2 + shift + raw.shape[1]]
        support += (neighbor * zt > 0.) & (abs(neighbor) >= 3.)
    broad = (abs(zt) > 6.).mean(axis=1) >= .25
    mask = (abs(zt) > 6.) & (abs(zw) > 6.) & tv & wv & ~cap & (support < 2) & ~broad[:, None]
    replacement = np.clip(np.expm1(tm + gain[:, None]), 0., 65535.)
    return mask, replacement


def natural(heats, check):
    audits, ledger, summary = [], [], []
    total_proposed = total_adopted = 0
    for h in heats:
        raw, wave, t = h['intensity'], h['wavelength_nm'], h['time_s']
        with np.load(DEEP / 'results/gain_natural_v1' / ('natural_' + h['heat'] + '.npz')) as z:
            rc, values = z['M3_gain_T31_W7_repair_rc'], z['M3_gain_T31_W7_repair_values']
        proposed = np.zeros(raw.shape, bool)
        proposed[rc[:, 0], rc[:, 1]] = True
        candidate = raw.copy()
        candidate[rc[:, 0], rc[:, 1]] = values
        boundary = np.minimum(np.arange(len(t)), len(t) - 1 - np.arange(len(t))) < 15
        adopted, checks = check.apply(h['heat'], raw, wave, proposed, candidate, boundary)
        clean = np.where(adopted, candidate, raw)
        assert np.array_equal(clean[~adopted], raw[~adopted]) and np.array_equal(clean[raw == 65535], raw[raw == 65535])
        for row, col in rc:
            audits.append((h['heat'], int(row), int(col), float(t[row]), float(wave[col]), float(raw[row, col]),
                           float(candidate[row, col]), float(clean[row, col]), bool(adopted[row, col]), bool(boundary[row])))
        for entry in checks:
            ledger.append((h['heat'], *entry))
        r, c = np.where(adopted)
        savemat(HERE / 'figure_inputs' / ('continuous_spectrum_' + h['heat'] + '.mat'),
                dict(time_s=t, wavelength_nm=wave, repaired_intensity=clean, capped_mask=raw == 65535,
                     repair_rc_index0=np.column_stack([r, c]), repair_values=clean[r, c],
                     recorded_intensity_units='Problem-labeled W/cm2; uncalibrated recorded scale'), do_compression=True)
        # Keep every original display node, making the local rendering comparison exact.
        it = np.unique(np.r_[np.arange(0, len(t), 5), len(t) - 1, np.flatnonzero((raw == 65535).any(axis=1)), rc[:, 0]]).astype(int)
        iw = np.unique(np.r_[np.arange(0, len(wave), 8), len(wave) - 1,
                            np.flatnonzero(((wave >= 586) & (wave <= 592)) | ((wave >= 763) & (wave <= 772))), rc[:, 1]]).astype(int)
        summary.append(dict(heat=h['heat'], proposed=int(proposed.sum()), adopted=int(adopted.sum()),
                            boundary_proposed=int(proposed[boundary].sum()), boundary_adopted=int(adopted[boundary].sum()),
                            relative_matrix_change=float(np.linalg.norm(clean - candidate) / np.linalg.norm(raw))))
        total_proposed += proposed.sum()
        total_adopted += adopted.sum()
        yield h, clean, it, iw
    audit = pd.DataFrame(audits, columns='heat row_index0 channel_index0 time_s wavelength_nm original proposed final adopted boundary'.split())
    diagnostics = pd.DataFrame(ledger, columns='heat row_index0 channel_index0 original proposed bridge ridge bridge_margin_log ridge_margin_log veto'.split())
    audit.to_csv(HERE / 'results/q1_final_node_decisions.csv', index=False)
    diagnostics.to_csv(HERE / 'results/q1_boundary_diagnostics.csv', index=False)
    pd.DataFrame(summary).to_csv(HERE / 'results/q1_resolution_by_heat.csv', index=False)
    assert total_proposed == 53 and total_adopted == 46
    resolved = audit[~audit.adopted].merge(diagnostics, on=['heat', 'row_index0', 'channel_index0'], validate='one_to_one', suffixes=('', '_check'))
    assert len(resolved) == 7 and resolved.boundary.all() and resolved.veto.all()
    resolved.to_csv(HERE / 'results/q1_resolved_seven.csv', index=False)


def injections(heats, check):
    rng = np.random.default_rng(2026112707)
    rows = []
    tick = time.perf_counter()
    for h in heats:
        for location, left in [('head', 0), ('tail', len(h['time_s']) - 91)]:
            raw = h['intensity'][left:left + 91].copy()
            ids = np.arange(len(raw)) + left
            boundary = np.minimum(ids, len(h['time_s']) - 1 - ids) < 15
            base, _ = propose(raw)
            positions = []
            for _ in range(5000):
                r = int(rng.choice(np.flatnonzero(boundary)))
                c = int(rng.integers(4, raw.shape[1] - 4))
                if not (100. < raw[r, c] < 15000.):
                    continue
                if any(abs(c - cc) < 8 and r == rr for rr, cc in positions):
                    continue
                positions.append((r, c))
                if len(positions) == 16:
                    break
            assert len(positions) == 16
            i, j = np.array(positions).T
            # Full-record cached masks and this legal window must match on scored boundaries.
            with np.load(DEEP / 'results/gain_natural_v1' / ('natural_' + h['heat'] + '.npz')) as z:
                cached = z['M3_gain_T31_W7_repair_rc']
            old = {(int(r), int(c)) for r, c in cached if r in ids[boundary]}
            actual = {(int(r + left), int(c)) for r, c in zip(*np.where(base & boundary[:, None]))}
            assert old == actual, (h['heat'], location, old ^ actual)
            for factor in [.5, 1.5, 2.5]:
                damaged = raw.copy()
                damaged[i, j] = np.rint(raw[i, j] * factor)
                proposed, candidate = propose(damaged)
                adopted, _ = check.apply(h['heat'], damaged, h['wavelength_nm'], proposed, candidate, boundary)
                baseline = np.where(proposed, candidate, damaged)
                final = np.where(adopted, candidate, damaged)
                injected = np.zeros(raw.shape, bool)
                injected[i, j] = True
                for method, mask, estimate in [('proposal', proposed, baseline), ('context_veto', adopted, final)]:
                    error = estimate[i, j] - raw[i, j]
                    raw_error = damaged[i, j] - raw[i, j]
                    rows.append((h['heat'], location, factor, method, len(i), int(mask[i, j].sum()),
                                 float(np.sum(error ** 2)), float(np.sum(raw_error ** 2)),
                                 int((mask & ~base & ~injected & boundary[:, None]).sum())))
        print('paired boundary test', h['heat'], 'elapsed', round(time.perf_counter() - tick), flush=True)
    f = pd.DataFrame(rows, columns='heat location factor method n hit sse untreated_sse off_injection_new'.split())
    f.to_csv(HERE / 'results/q1_consensus_injections.csv', index=False)
    byheat = f.groupby(['heat', 'factor', 'method'])[['n', 'hit', 'sse', 'untreated_sse', 'off_injection_new']].sum()
    byheat['recall'] = byheat.hit / byheat.n
    byheat['recovery_ratio'] = np.sqrt(byheat.sse / byheat.untreated_sse)
    byheat.reset_index().to_csv(HERE / 'results/q1_consensus_injections_by_heat.csv', index=False)
    macro = byheat.groupby(['factor', 'method'])[['recall', 'recovery_ratio', 'off_injection_new']].mean().reset_index()
    macro.to_csv(HERE / 'figure_inputs/q1_consensus_injection_macro.csv', index=False)
    print(macro.round(6).to_string(index=False), flush=True)


def main():
    started = time.perf_counter()
    heats = load_heats()
    check = ContextCheck(heats)
    surfaces = {}
    with threadpool_limits(limits=2):
        for k, (h, clean, it, iw) in enumerate(natural(heats, check), 1):
            cr, cc = np.where(h['intensity'] == 65535)
            surfaces.update({f'heat{k}': h['heat'], f't{k}': h['time_s'][it], f'w{k}': h['wavelength_nm'][iw],
                             f'z{k}': np.log10(clean[np.ix_(it, iw)] + 1.), f'cap_t{k}': h['time_s'][cr],
                             f'cap_w{k}': h['wavelength_nm'][cc]})
        savemat(HERE / 'figure_inputs/surfaces.mat', surfaces, do_compression=True)
        summary = pd.read_csv(HERE / 'results/q1_resolution_by_heat.csv')
        coverage = pd.read_csv(HERE / 'figure_inputs/heat_summary.csv')
        coverage['repaired'] = coverage.heat.map(summary.set_index('heat').adopted)
        coverage.to_csv(HERE / 'figure_inputs/heat_summary.csv', index=False)
        decisions = pd.read_csv(HERE / 'results/q1_final_node_decisions.csv')
        decisions[decisions.adopted].rename(columns={'final': 'replacement'})[['heat', 'time_s', 'wavelength_nm', 'row_index0', 'channel_index0', 'original', 'replacement']].to_csv(HERE / 'figure_inputs/spectral_repair_audit.csv', index=False)
        injections(heats, check)
    parent = ROOT / 'competition/paper/full10_second_draft_20261127'
    unaffected = {str(p.relative_to(parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  [parent / 'results/macro_metrics.csv', parent / 'results/window_macro.csv', parent / 'results/predictions.csv']}
    assert all(hashlib.sha256((HERE / rel).read_bytes()).hexdigest() == value for rel, value in unaffected.items())
    report = dict(status='PASS', proposal_count=53, accepted_count=46, boundary_proposals=47, boundary_accepted=40,
                  reverted_count=7, rule='At native first/last 15 frames, veto iff both absolute-log1p context distances do not improve after the proposed temporal repair; ties retain the record.',
                  donor_support='Other same-grid heats only; target heat excluded; fixed ridge penalty .01; shared wavelength context acknowledged.',
                  injected_nodes_per_method=960, seed=2026112707, elapsed_s=time.perf_counter() - started,
                  code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  unchanged_prediction_files=unaffected,
                  limitation='The decision closes data processing. Paired perturbations test recovery of recorded values and do not identify unknown natural clean intensities.')
    (HERE / 'results/q1_resolution_run.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
