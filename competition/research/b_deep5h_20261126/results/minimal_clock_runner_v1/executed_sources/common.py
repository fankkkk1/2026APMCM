"""Shared contracts for the isolated five-hour developmental study.

Run from the parent project with its .venv interpreter. No plotting in Python.
"""
from __future__ import annotations
import hashlib
import json
import sys
import time
import warnings
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.cross_decomposition import PLSRegression
from sklearn.model_selection import GroupKFold

STAGE = Path(__file__).resolve().parents[1]
ROOT = STAGE.parents[2]
FROZEN = ROOT / "competition/src/b/full10"
sys.path.insert(0, str(FROZEN))
from refinement_common import load_heats, quality_mask, metrics, HGB, ema
from refinement_featurebank import external93, features

SEED = 2026112617
DT = .5


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, value):
    def default(x):
        if isinstance(x, np.ndarray): return x.tolist()
        if isinstance(x, np.generic): return x.item()
        if isinstance(x, Path): return str(x)
        raise TypeError(type(x).__name__)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                               allow_nan=False, default=default), encoding="utf8")


def begin(name, parameters):
    out = STAGE / "results" / name
    out.mkdir(exist_ok=False)
    files = []
    for f in sorted(Path(__file__).parent.glob("*.py")):
        target = out / "executed_sources" / f.name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(f.read_bytes())
        files.append(dict(path=str(f.relative_to(ROOT)), sha256=digest(f)))
    save(out / "design.json", dict(started_utc=datetime.now(timezone.utc).isoformat(),
         parameters=parameters, seed=SEED, sources=files,
         scope="New developmental study; frozen parent delivery unchanged"))
    return out


def fit_hgb(x, y, xt, weight=None, config=None):
    pars = {**HGB, **(config or {})}
    pred = np.empty((len(xt), y.shape[1]))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for j in range(y.shape[1]):
            m = HistGradientBoostingRegressor(**pars)
            m.fit(x, y[:, j], sample_weight=weight)
            pred[:, j] = m.predict(xt)
    if caught:
        raise RuntimeError("Model warning requires review: " + repr([str(w.message) for w in caught]))
    if not np.isfinite(pred).all(): raise ValueError("Nonfinite HGB prediction")
    return pred


def fit_pls(x, y, xt, components=4):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        m = PLSRegression(n_components=components, scale=True, max_iter=2000, tol=1e-6)
        m.fit(x, y)
        pred = m.predict(xt)
    if caught: raise RuntimeError("PLS warning requires review: " + repr([str(w.message) for w in caught]))
    if not np.isfinite(pred).all(): raise ValueError("Nonfinite PLS prediction")
    return pred


def cache_data():
    sources = [Path(__file__), FROZEN / "refinement_featurebank.py", FROZEN / "refinement_common.py"]
    source_key=hashlib.sha256("".join(digest(p) for p in sources).encode()).hexdigest()[:12]
    dest = STAGE / f"results/feature_cache_{source_key}.npz"
    receipt = dest.with_suffix(".json")
    if dest.exists():
        r = json.loads(receipt.read_text(encoding="utf8"))
        if digest(dest) != r["output_sha256"]: raise ValueError("Feature cache drift")
        for row in r["inputs"]:
            if digest(ROOT / row["path"]) != row["sha256"]: raise ValueError("Input drift")
        for row in r["sources"]:
            if digest(ROOT / row["path"]) != row["sha256"]: raise ValueError("Feature-cache source drift")
        with np.load(dest) as z: return {k: z[k].copy() for k in z.files}
    start = time.perf_counter()
    heats = load_heats()
    pieces = {k: [] for k in ["x93", "proc16", "C", "y", "t", "g", "keep", "attachment"]}
    inputs = []
    for h in heats:
        b = features(h)
        pieces["x93"].append(b["optical93"])
        pieces["proc16"].append(b["fusion93_process16"][:, 93:])
        pieces["C"].append(h["oxygen_m3"])
        pieces["y"].append(h["gas"])
        pieces["t"].append(h["time_s"])
        pieces["g"].append(np.repeat(h["heat"], len(h["time_s"])))
        pieces["keep"].append(quality_mask(h["heat"], h["time_s"]))
        pieces["attachment"].append(np.repeat(h["attachment"], len(h["time_s"])))
        inputs.append(dict(path=h["path"], sha256=h["sha256"]))
    d = {k: np.concatenate(v) for k, v in pieces.items()}
    assert d["x93"].shape == (13589, 93) and d["keep"].sum() == 13446
    np.savez_compressed(dest, **d)
    save(receipt, dict(status="PASS", seconds=time.perf_counter()-start, inputs=inputs,
         output_sha256=digest(dest), rows=len(d["t"]), heats=10,
         sources=[dict(path=str(p.relative_to(ROOT)), sha256=digest(p)) for p in sources],
         feature_order="x93 exactly fixed reviewed bank; proc16 from reviewed raw causal process_state"))
    return d


def feature_sets(d):
    x, p = d["x93"], d["proc16"]
    return {
        "oxygen": (d["C"][:, None] / 1000).astype(np.float32),
        "process2": p[:, [1, 3]],
        "process16": p,
        "optical93": x,
        "shape82": x[:, :82],
        "brightness4": x[:, 88:92],
        "contrasts6": x[:, 82:88],
        "shape_brightness86": x[:, np.r_[np.arange(82), np.arange(88,92)]],
        "optical_no_caps92": x[:, :92],
        "fusion95": np.column_stack([x, p[:, [1, 3]]]),
        "fusion_shape84": np.column_stack([x[:, :82], p[:, [1, 3]]]),
        "fusion_brightness6": np.column_stack([x[:, 88:92], p[:, [1, 3]]]),
    }


def paired(d, H=0, common=False):
    offset = int(round(H / DT))
    if offset * DT != H: raise ValueError("Off-grid horizon")
    origin, target = [], []
    for h in np.unique(d["g"]):
        ix = np.flatnonzero(d["g"] == h)
        j = np.arange(max(offset, 120 if common else 0), len(ix))
        target.extend(ix[j]); origin.extend(ix[j-offset])
    return np.asarray(origin), np.asarray(target)


def append_predictions(rows, d, target, pred, origin=None, **identity):
    truth = d["y"][target]
    origin = target if origin is None else origin
    for j, gas in enumerate(["CO2", "CO"]):
        rows.append(pd.DataFrame(dict(**identity, heat=d["g"][target], gas=gas,
             target_time_s=d["t"][target], truth=truth[:, j],
             origin_time_s=d["t"][origin], origin_C_m3=d["C"][origin],
             prediction_raw=pred[:, j], prediction=np.maximum(pred[:, j], 0),
             quality_keep=d["keep"][target])))


def export_predictions(out, frames):
    table = pd.concat(frames, ignore_index=True)
    table.to_csv(out / "predictions.csv", index=False)
    ids = [k for k in table.columns if k not in ["heat", "gas", "target_time_s", "origin_time_s", "origin_C_m3", "truth", "prediction_raw", "prediction", "quality_keep"]]
    rows = []
    for ident, dd in table.groupby(ids + ["heat", "gas"], dropna=False):
        identity = dict(zip(ids + ["heat", "gas"], ident if isinstance(ident, tuple) else (ident,)))
        for evaluation, take in [("full", np.ones(len(dd), bool)), ("quality_masked", dd.quality_keep.to_numpy())]:
            z = dd.loc[take].sort_values("target_time_s")
            if not len(z): continue
            y, p = z.truth.to_numpy(), z.prediction.to_numpy()
            e = p-y; var = np.sum((y-y.mean())**2)
            cuts = np.r_[0, np.flatnonzero(np.diff(z.target_time_s) > .50000001)+1, len(z)]
            obs = sum(np.trapezoid(y[a:b], z.target_time_s.iloc[a:b]) for a,b in zip(cuts[:-1],cuts[1:]))
            est = sum(np.trapezoid(p[a:b], z.target_time_s.iloc[a:b]) for a,b in zip(cuts[:-1],cuts[1:]))
            rows.append(dict(**identity, evaluation=evaluation, n=len(y),
                 rmse=float(np.sqrt(np.mean(e**2))), mae=float(np.mean(abs(e))),
                 r2=float(1-np.sum(e**2)/var) if var else np.nan,
                 observed_volume_m3=obs, predicted_volume_m3=est,
                 absolute_relative_volume_error=abs(est-obs)/obs if obs else np.nan))
    scores = pd.DataFrame(rows)
    scores.to_csv(out / "per_heat_metrics.csv", index=False)
    keys = ids + ["evaluation", "gas"]
    macro = scores.groupby(keys, dropna=False, as_index=False).agg(
         rmse=("rmse", "mean"), mae=("mae", "mean"), r2=("r2", "mean"),
         worst_rmse=("rmse", "max"), volume_error=("absolute_relative_volume_error", "mean"),
         heats=("heat", "nunique"), n=("n", "sum"))
    macro.to_csv(out / "macro_metrics.csv", index=False)
    return macro
