"""Nested residual shrinkage and support-domain expert/pool integration.

Fitting sets are explicit heat sets. Inner held labels cannot enter fits/scales.
No model is selected using the outer held heat. No offline spectral smoothing.
"""
from __future__ import annotations
import argparse
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from common import (STAGE, ROOT, save, digest, begin, cache_data, feature_sets,
                    paired, fit_hgb, append_predictions, export_predictions)

ALPHAS = [0., .1, .25, .5, 1.]
BETAS = [0., .25, .5, .75, 1.]
BANDWIDTHS = [.5, 1., 2., "uniform"]


def loss_by_heat(y, p, groups):
    p = np.maximum(p, 0)
    return np.mean([np.sqrt(np.mean((y[groups == h]-p[groups == h])**2, axis=0))
                    for h in np.unique(groups)], axis=0)


def select_minimum(values, parameter_keys):
    best = np.min(np.asarray([r["loss"] for r in values]), axis=0)
    selected = []
    for gas in range(2):
        near = [r for r in values if r["loss"][gas] <= best[gas] + 1e-12]
        selected.append(min(near, key=parameter_keys))
    return selected


class Data:
    def __init__(self, d, H=0, common=True, config=None):
        self.raw = d
        self.origin, self.target = paired(d, H, common)
        self.x = {k: v[self.origin] for k,v in feature_sets(d).items()}
        self.y = d["y"][self.target]
        self.g = d["g"][self.target]
        self.groups = tuple(np.unique(self.g))
        self.config = config or {}
        self.cache = {}
        self.ledger = []
        self.profiles = {}
        self.C = d["C"][self.origin]
        fullz = np.column_stack([d["proc16"][:,3], d["x93"][:,89],
                                d["x93"][:,85], d["x93"][:,86]])
        self.z = fullz[self.origin]

    def mask(self, sources):
        return np.isin(self.g, sources)

    def pool(self, sources, bank="oxygen"):
        sources = tuple(sorted(sources))
        if not sources: raise ValueError("Empty training group")
        key = (sources, bank)
        if key not in self.cache:
            train = self.mask(sources)
            self.cache[key] = fit_hgb(self.x[bank][train], self.y[train],
                                     self.x[bank], config=self.config)
            self.ledger.append(dict(kind="direct_model", sources=sources, bank=bank,
                                    training_rows=int(train.sum())))
        return self.cache[key]

    def crossfit_residuals(self, sources):
        sources = tuple(sorted(sources))
        if len(sources) < 2: raise ValueError("Need two groups for residual crossfit")
        train = self.mask(sources)
        residual = np.full_like(self.y, np.nan)
        ledger = []
        for held in sources:
            base_sources = tuple(h for h in sources if h != held)
            ix = self.g == held
            residual[ix] = self.y[ix] - self.pool(base_sources)[ix]
            ledger.append(dict(residual_group=held, baseline_sources=base_sources))
        assert np.isfinite(residual[train]).all()
        return train, residual, ledger

    def residual(self, sources, bank):
        sources = tuple(sorted(sources))
        key = (sources, "residual_" + bank)
        if key not in self.cache:
            train, r, ledger = self.crossfit_residuals(sources)
            self.cache[key] = fit_hgb(self.x[bank][train], r[train], self.x[bank],
                                     config=self.config)
            self.ledger.append(dict(kind="residual_model", sources=sources, bank=bank,
                                    training_rows=int(train.sum()), crossfits=ledger))
        return self.cache[key]

    def profile(self, source):
        if source not in self.profiles:
            use = np.flatnonzero(self.g == source)
            order = np.argsort(self.C[use], kind="stable")
            c, z = self.C[use][order], self.z[use][order]
            left = np.searchsorted(c, self.C-100, side="left")
            right = np.searchsorted(c, self.C+100, side="right")
            supported = right-left >= 10
            m = np.zeros((len(self.y), 4))
            for i in np.flatnonzero(supported):
                m[i] = np.median(z[left[i]:right[i]], axis=0)
            self.profiles[source] = (m, supported)
        return self.profiles[source]

    def experts(self, sources, bandwidth, bank="fusion95"):
        sources = tuple(sorted(sources))
        train = self.mask(sources)
        scale = np.maximum(np.subtract(*np.percentile(self.z[train], [75,25], axis=0)), .05)
        logw, expert = [], []
        for h in sources:
            m, support = self.profile(h)
            distance = np.mean(((self.z-m)/scale)**2, axis=1)
            lw = np.zeros(len(self.y)) if bandwidth == "uniform" else -distance/(2*bandwidth**2)
            logw.append(np.where(support, lw, -np.inf))
            expert.append(self.pool((h,), bank))
        logw = np.column_stack(logw)
        support = np.isfinite(logw).any(axis=1)
        weights = np.zeros_like(logw)
        a = logw[support]
        a = np.exp(a - np.max(a,axis=1,keepdims=True))
        weights[support] = a / a.sum(axis=1,keepdims=True)
        assert np.all(weights >= 0)
        assert np.allclose(weights.sum(axis=1)[support], 1, atol=1e-12, rtol=0)
        assert np.all(weights[~support] == 0)
        pred = np.einsum("ij,ijk->ik", weights, np.stack(expert, axis=1))
        # Unsupported rows deliberately return the pooled model, not zero.
        pooled = self.pool(sources, bank)
        pred[~support] = pooled[~support]
        return pred, weights, support, scale


def residual_outer(data, held, bank):
    S = tuple(h for h in data.groups if h != held)
    if len(S) < 3: raise ValueError("Nested residual selection needs three training heats")
    validation = data.mask(S)
    inner_base = np.full_like(data.y, np.nan)
    inner_resid = np.full_like(data.y, np.nan)
    for j in S:
        A = tuple(h for h in S if h != j)
        ix = data.g == j
        inner_base[ix] = data.pool(A)[ix]
        inner_resid[ix] = data.residual(A, bank)[ix]
    trials = [dict(alpha=a, loss=loss_by_heat(data.y[validation],
               inner_base[validation]+a*inner_resid[validation], data.g[validation]).tolist())
              for a in ALPHAS]
    chosen = select_minimum(trials, lambda r:r["alpha"])
    alpha = np.array([r["alpha"] for r in chosen])
    test = data.g == held
    base = data.pool(S)[test]
    pred = base + alpha * data.residual(S, bank)[test]
    assert held not in S
    return pred, base, dict(held=held, sources=S, bank=bank, alpha=alpha,
                           trials=trials, inner_validation=S)


def gating_outer(data, held, bank="fusion95"):
    S = tuple(h for h in data.groups if h != held)
    validation = data.mask(S)
    inner_pool = np.full_like(data.y, np.nan)
    expert_candidates = {str(b):np.full_like(data.y,np.nan) for b in BANDWIDTHS}
    for j in S:
        A = tuple(h for h in S if h != j)
        ix = data.g == j
        inner_pool[ix] = data.pool(A, bank)[ix]
        for bw in BANDWIDTHS:
            ep, _, _, _ = data.experts(A, bw, bank)
            expert_candidates[str(bw)][ix] = ep[ix]
    trials = []
    for bw in BANDWIDTHS:
        for beta in BETAS:
            pred = (1-beta)*inner_pool[validation]+beta*expert_candidates[str(bw)][validation]
            trials.append(dict(beta=beta, bandwidth=bw,
                 loss=loss_by_heat(data.y[validation], pred, data.g[validation]).tolist()))
    def order(r):
        return (r["beta"], -float("inf") if r["bandwidth"] == "uniform" else -r["bandwidth"])
    chosen = select_minimum(trials, order)
    test = data.g == held
    base = data.pool(S, bank)[test]
    pred = base.copy()
    details = []
    for gas, c in enumerate(chosen):
        expert, weight, support, scale = data.experts(S, c["bandwidth"], bank)
        b = c["beta"]
        pred[:,gas] = (1-b)*base[:,gas]+b*expert[test,gas]
        if b == 0: assert np.array_equal(pred[:,gas],base[:,gas])
        assert np.array_equal(expert[test][~support[test]],base[~support[test]])
        details.append(dict(gas=["CO2","CO"][gas], beta=b, bandwidth=c["bandwidth"],
              unsupported_test_rows=int((~support[test]).sum()), scale=scale,
              weight_sum_error=float(np.max(abs(weight.sum(axis=1)[support]-1))),
              source_heats=S))
    return pred, base, dict(held=held, bank=bank, sources=S, selected=details,
                           trials=trials, inner_validation=S)


def evaluate(mode, output, horizons):
    out = begin(output, dict(mode=mode, horizons=horizons, alphas=ALPHAS,
               betas=BETAS, bandwidths=BANDWIDTHS, nested="LOHO inside outer LOHO",
               primary_training="full raw labels", evaluation="common targets v>=60s"))
    start = time.perf_counter(); d=cache_data(); frames=[]; choices=[]
    for H in horizons:
        data=Data(d,H,common=True)
        banks=["process2","optical93","fusion95"] if mode=="residual" else ["fusion95"]
        for bank in banks:
            for held in data.groups:
                test=data.g==held
                result = residual_outer(data,held,bank) if mode=="residual" else gating_outer(data,held,bank)
                pred,base,choice=result
                choices.append(dict(horizon_s=H, **choice))
                append_predictions(frames,d,data.target[test],pred,origin=data.origin[test],
                                   study=mode, model=bank+"_nested", horizon_s=H)
                append_predictions(frames,d,data.target[test],base,origin=data.origin[test],
                                   study=mode, model=bank+"_matched_base", horizon_s=H)
                save(out/"choices.json",choices)
                print(dict(event="outer",study=mode,H=H,bank=bank,held=held,
                           seconds=round(time.perf_counter()-start,2)),flush=True)
        save(out/f"fit_ledger_H{H:g}.json",data.ledger)
    macro=export_predictions(out,frames)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),horizons=horizons,outer_heats=10,
         note="Developmental nested model selection; no physical delay identification or untouched final test"))
    print(macro.to_string(index=False),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["residual","gating"])
    p.add_argument("--output",required=True);p.add_argument("--horizons",nargs="+",type=float,default=[0,20,60])
    a=p.parse_args()
    with threadpool_limits(limits=4):evaluate(a.mode,a.output,a.horizons)
