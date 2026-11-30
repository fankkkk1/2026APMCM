"""Bounded B-problem feasibility checks, not final competition results.

Read frozen report/configuration first. Run from project root:
 .venv/Scripts/python.exe -X utf8 competition/src/b/feasibility.py minimal --output minimal_v1
 .venv/Scripts/python.exe -X utf8 competition/src/b/feasibility.py evaluate --horizons 0 20 --output development_v1
All plotting and figure export are performed separately in MATLAB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import BSpline, PchipInterpolator
from scipy.ndimage import median_filter
from scipy.optimize import lsq_linear, nnls
from sklearn.cross_decomposition import PLSRegression
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[4]
LOG = ROOT / "competition/logs/repro/b_full10_20261126"
DERIVED = ROOT / "competition/data/derived/B_2026_updated_20261126"
CONFIG = json.loads((LOG / "prototype_config.json").read_text(encoding="utf-8"))
DT = CONFIG["dt_s"]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def load_heats() -> list[dict]:
    index = json.loads((DERIVED / "index.json").read_text(encoding="utf-8"))
    heats = []
    for item in index:
        path = ROOT / item["path"]
        if digest(path) != item["sha256"]:
            raise ValueError(f"Input digest drift: {path}")
        with np.load(path) as data:
            heat = {k: data[k].copy() for k in data.files}
        heat.update(heat=item["heat"], attachment=item["attachment"], path=item["path"], sha256=item["sha256"])
        heat["gas"] = np.column_stack([heat["co2_m3_s"], heat["co_m3_s"]])
        heats.append(heat)
    return heats


def oxygen_spline(t: np.ndarray, cumulative: np.ndarray, spacing: float | None = None,
                  penalty: float | None = None, keep: np.ndarray | None = None) -> dict:
    """Positive cubic B-spline flow fitted to integrated observations by IRLS."""
    spacing = CONFIG["flow_knot_spacing_s"] if spacing is None else spacing
    penalty = CONFIG["flow_penalty"] if penalty is None else penalty
    degree = CONFIG["flow_spline_degree"]
    breaks = np.arange(t[0] + spacing, t[-1], spacing)
    knots = np.r_[np.repeat(t[0], degree+1), breaks, np.repeat(t[-1], degree+1)]
    count = len(knots) - degree - 1
    basis = BSpline(knots, np.eye(count), degree, axis=0, extrapolate=False)
    primitive = basis.antiderivative()
    integration = primitive(t) - primitive(t[0])
    positive = np.diff(cumulative)
    positive = positive[positive > 0]
    scale_c = max(float(np.median(positive)) if positive.size else .01, .01)
    scale_q = scale_c / DT
    design = integration * (scale_q / scale_c)
    response = (cumulative - cumulative[0]) / scale_c
    mask = np.ones(len(t), dtype=bool) if keep is None else np.asarray(keep, dtype=bool)
    second = np.diff(np.eye(count), n=2, axis=0)
    weights = np.ones(mask.sum())
    old_obj = np.inf
    solver = None
    trajectory = []
    for iteration in range(CONFIG["irls_max_iter"]):
        a = design[mask] * np.sqrt(weights[:, None] / mask.sum())
        b = response[mask] * np.sqrt(weights / mask.sum())
        if penalty:
            a = np.vstack([a, np.sqrt(penalty / max(1, len(second))) * second])
            b = np.r_[b, np.zeros(len(second))]
        solver = lsq_linear(a, b, bounds=(0, np.inf), method="bvls",
                            tol=CONFIG["bounded_lsq_tolerance"],
                            max_iter=CONFIG["bounded_lsq_max_iter"])
        if not solver.success or not np.isfinite(solver.x).all():
            raise RuntimeError(f"Flow solver failed: {solver.message}")
        residual = design[mask] @ solver.x - response[mask]
        delta = CONFIG["huber_delta"]
        absolute = np.abs(residual)
        huber = np.where(absolute <= delta, .5*residual**2, delta*(absolute-.5*delta))
        obj = float(huber.mean() + .5*penalty*np.mean((second @ solver.x)**2))
        trajectory.append(obj)
        weights = np.minimum(1, delta / np.maximum(absolute, 1e-12))
        if np.isfinite(old_obj) and abs(old_obj-obj) <= CONFIG["irls_relative_objective_tolerance"]*max(abs(old_obj), 1e-12):
            break
        old_obj = obj
    coefficients = solver.x * scale_q
    flow_function = BSpline(knots, coefficients, degree, extrapolate=False)
    volume_primitive = flow_function.antiderivative()
    c_fit = cumulative[0] + volume_primitive(t) - volume_primitive(t[0])
    q_fit = flow_function(t)
    return {
        "q": q_fit, "c": c_fit, "function": flow_function,
        "primitive": volume_primitive, "iterations": iteration+1,
        "status": int(solver.status), "solver_message": str(solver.message),
        "coefficients_min": float(coefficients.min()), "objective_history": trajectory,
        "scale_c": scale_c, "scale_q": scale_q, "knots": knots, "coefficients": coefficients,
        "spacing_s": spacing, "penalty": penalty,
    }


def offline_spectral_check(heat: dict) -> dict:
    """Candidate flags, repair and interpolation checks; not denoising truth."""
    raw = heat["intensity"]
    half = CONFIG["hampel_offline_window_samples"] // 2
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(raw, ((half, half), (0, 0)), mode="edge"),
        window_shape=CONFIG["hampel_offline_window_samples"], axis=0)
    median = np.median(windows, axis=-1)
    # Strict window MAD: every sample in a window uses that window's center.
    mad = np.median(np.abs(windows-median[..., None]), axis=-1)
    scale = np.maximum(CONFIG["hampel_MAD_factor"]*mad, CONFIG["hampel_scale_floor_intensity"])
    candidates = np.abs(raw-median) > CONFIG["hampel_candidate_threshold"]*scale
    saturated = raw == 65535
    # A coherent broadband transient is not classified as a sparse isolated error.
    broad = candidates.mean(axis=1) >= .25
    exploratory_repair = candidates & ~saturated & ~broad[:, None]
    cleaned = np.where(exploratory_repair, median, raw)
    grid = np.arange(341., 1023.+.5, 1.)
    along_wave = PchipInterpolator(heat["wavelength_nm"], cleaned, axis=1, extrapolate=False)(grid)
    surface = PchipInterpolator(heat["time_s"], along_wave, axis=0, extrapolate=False)
    selected = np.linspace(0, len(raw)-1, 17).round().astype(int)
    error = float(np.max(np.abs(surface(heat["time_s"][selected]) - along_wave[selected])))
    query_t = np.linspace(0, heat["time_s"][-1], 231)
    values = surface(query_t)
    if not np.isfinite(values).all() or values.min() < -1e-9:
        raise AssertionError("Nonfinite or negative continuous spectral values")
    return {
        "heat": heat["heat"], "candidate_count": int(candidates.sum()),
        "exploratory_repair_count": int(exploratory_repair.sum()),
        "saturation_platform_count": int(saturated.sum()),
        "coherent_transient_rows_retained": int(broad.sum()),
        "node_interpolation_max_abs_error": error,
        "dense_query_shape": list(values.shape),
        "dense_query_min": float(values.min()), "dense_query_max": float(values.max()),
        "limitations": "Candidate repairs are a feasibility version, not confirmed bad-pixel truth; saturation retained; no real denoising accuracy claimed",
    }


def base_spectral_features(heat: dict, raw: np.ndarray | None = None) -> np.ndarray:
    raw = heat["intensity"] if raw is None else raw
    grid = np.arange(CONFIG["spectral_grid_nm"]["min"], CONFIG["spectral_grid_nm"]["max"]+.5,
                     CONFIG["spectral_grid_nm"]["step"])
    aligned = PchipInterpolator(heat["wavelength_nm"], raw, axis=1, extrapolate=False)(grid)
    # Pointwise transform with a numerical 1-unit reference, not calibrated radiance.
    x = np.log1p(aligned)
    x = np.column_stack([x, np.log1p(np.mean(raw, axis=1)), np.mean(raw == 65535, axis=1)])
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite aligned features")
    return x.astype(np.float32)


def causal_lags(base: np.ndarray) -> np.ndarray:
    rows = np.arange(len(base))
    return np.column_stack([base[np.maximum(rows-int(round(lag/DT)), 0)]
                            for lag in CONFIG["lags_s"]])


def feature_sets(heats: list[dict]) -> dict[str, np.ndarray]:
    start = time.perf_counter()
    features = {}
    for heat in heats:
        features[heat["heat"]] = causal_lags(base_spectral_features(heat))
    print(json.dumps({"event": "features_ready", "seconds": time.perf_counter()-start,
                      "dimension": next(iter(features.values())).shape[1]}), flush=True)
    return features


def dataset(heats: list[dict], features: dict, horizon: float) -> tuple:
    offset = int(round(horizon/DT))
    if not np.isclose(offset*DT, horizon):
        raise ValueError("Horizon must align to the stated sample interval")
    xs, ys, groups, origins = [], [], [], []
    for heat in heats:
        if heat["heat"] == CONFIG["blind_heat"]:
            continue
        end = len(heat["time_s"]) - offset
        if end <= 0:
            continue
        xs.append(features[heat["heat"]][:end])
        ys.append(heat["gas"][offset:])
        groups.extend([heat["heat"]]*end)
        origins.extend(heat["time_s"][:end])
    return np.concatenate(xs), np.concatenate(ys), np.asarray(groups), np.asarray(origins)


def metrics(y: np.ndarray, prediction: np.ndarray) -> list[dict]:
    mapped = np.maximum(prediction, 0)
    result = []
    for j, gas in enumerate(["CO2", "CO"]):
        result.append({
            "gas": gas, "n": len(y), "mae": float(mean_absolute_error(y[:, j], mapped[:, j])),
            "rmse": float(np.sqrt(mean_squared_error(y[:, j], mapped[:, j]))),
            "r2": float(r2_score(y[:, j], mapped[:, j])) if np.ptp(y[:, j]) > 0 else None,
            "negative_before_map_fraction": float(np.mean(prediction[:, j] < 0)),
            "observed_integral_m3": float(np.trapezoid(y[:, j], dx=DT)),
            "predicted_integral_m3": float(np.trapezoid(mapped[:, j], dx=DT)),
        })
    return result


def fit_pls(x: np.ndarray, y: np.ndarray, components: int) -> PLSRegression:
    model = PLSRegression(n_components=components, scale=True,
                          max_iter=CONFIG["pls_max_iter"], tol=CONFIG["pls_tol"])
    model.fit(x, y)
    if not np.isfinite(model.coef_).all():
        raise ValueError("Nonfinite PLS coefficients")
    return model


def lag_profile(q: np.ndarray, gas: np.ndarray, starts: np.ndarray, max_lag: int) -> np.ndarray:
    """Fixed source support, positive lag = later gas. Return signed profile."""
    x = np.diff(q[starts])
    x = x - x.mean()
    norm_x = np.linalg.norm(x)
    result = np.full(max_lag+1, np.nan)
    if norm_x <= np.sqrt(np.finfo(float).eps)*max(1, np.linalg.norm(q[starts])):
        return result
    for shift in range(max_lag+1):
        y = np.diff(gas[starts+shift])
        y -= y.mean()
        norm_y = np.linalg.norm(y)
        if norm_y > np.sqrt(np.finfo(float).eps)*max(1, np.linalg.norm(gas[starts+shift])):
            result[shift] = float(np.dot(x, y)/(norm_x*norm_y))
    return result


def synthetic_lag_check() -> dict:
    t = np.arange(0, 250.5, DT)
    q = 5 + np.sin(.3*t) + .3*np.cos(.7*t)
    true_delay = 12.
    g = 10 + 2*np.sin(.3*(t-true_delay)) + .6*np.cos(.7*(t-true_delay))
    source = np.arange(40, 40+181)  # actual 90 s span
    profile = lag_profile(q, g, source, 120)
    estimated = float(np.nanargmax(np.abs(profile))*DT)
    if estimated != true_delay:
        raise AssertionError(f"Lag sign check failed: {estimated} != {true_delay}")
    return {"source": "constructed deterministic example, not contest evidence",
            "true_delay_s": true_delay, "estimated_delay_s": estimated,
            "peak_correlation": float(np.nanmax(profile))}


def minimal(heats: list[dict], out: Path) -> None:
    start = time.perf_counter()
    chosen = next(h for h in heats if h["heat"] == CONFIG["single_holdout_for_P1"])
    spectral = offline_spectral_check(chosen)
    flow = oxygen_spline(chosen["time_s"], chosen["oxygen_m3"])
    dense_t = np.linspace(0, chosen["time_s"][-1], 20001)
    numerical_volume = float(np.trapezoid(flow["function"](dense_t), dense_t))
    analytic_volume = float(flow["c"][-1]-flow["c"][0])
    absolute_volume_error = abs(numerical_volume-analytic_volume)
    if flow["coefficients_min"] < -1e-10 or absolute_volume_error > .01:
        raise AssertionError("Flow positivity or integration identity failed")
    raw = chosen["intensity"].copy()
    cut = min(200, len(raw)//2)
    raw[cut+1:] += 100000
    original = causal_lags(base_spectral_features(chosen))
    altered = causal_lags(base_spectral_features(chosen, raw))
    prefix_error = float(np.max(np.abs(original[:cut+1]-altered[:cut+1])))
    if prefix_error != 0:
        raise AssertionError("Future optical observations changed past features")
    del raw, original, altered
    features = feature_sets(heats)
    x, y, groups, times = dataset(heats, features, 20)
    test = groups == chosen["heat"]
    train = ~test
    if set(groups[train]) & set(groups[test]):
        raise AssertionError("Heat leakage")
    fit_start = time.perf_counter()
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        model = fit_pls(x[train], y[train], 8)
    prediction = model.predict(x[test])
    result = {
        "stage": "P1 bounded minimal feasibility, not final model validation",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "report_sha256": digest(ROOT/"题目分析报告.md"), "code_sha256": digest(Path(__file__)),
        "configuration_sha256": digest(LOG/"prototype_config.json"),
        "spectral": spectral,
        "oxygen": {
            "heat": chosen["heat"], "solver_status": flow["status"],
            "iterations": flow["iterations"], "coefficients_min": flow["coefficients_min"],
            "q_min": float(flow["q"].min()), "q_max": float(flow["q"].max()),
            "c_fit_rmse_m3": float(np.sqrt(np.mean((flow["c"]-chosen["oxygen_m3"])**2))),
            "analytic_increment_m3": analytic_volume, "dense_numerical_increment_m3": numerical_volume,
            "integral_check_abs_m3": absolute_volume_error,
        },
        "lag_sign_check": synthetic_lag_check(),
        "causality": {"altered_future_only": True, "prefix_feature_max_abs_difference": prefix_error},
        "prediction": {
            "held_out_heat": chosen["heat"], "training_heats": sorted(set(groups[train])),
            "train_rows": int(train.sum()), "test_rows": int(test.sum()), "horizon_s": 20,
            "components": 8, "feature_dimension": int(x.shape[1]), "metrics": metrics(y[test], prediction),
            "fit_seconds": time.perf_counter()-fit_start, "warnings": [str(w.message) for w in captured],
        },
        "elapsed_seconds": time.perf_counter()-start,
        "limitations": [
            "Single held-out heat is an implementation check, not a whole-study final performance estimate",
            "No known true physical delay or clean spectrum is supplied",
            "Blind heat labels are not used for training or scoring",
            "Synthetic lag orientation check does not establish actual data delay",
        ],
    }
    pd.DataFrame({"origin_time_s": times[test], "target_time_s": times[test]+20,
                  "co2_true": y[test,0], "co_true": y[test,1],
                  "co2_pred_raw": prediction[:,0], "co_pred_raw": prediction[:,1],
                  "co2_pred": np.maximum(prediction[:,0],0), "co_pred": np.maximum(prediction[:,1],0)}).to_csv(out/"minimal_predictions.csv",index=False)
    pd.DataFrame({"time_s": chosen["time_s"], "oxygen_observed_m3": chosen["oxygen_m3"],
                  "oxygen_fitted_m3": flow["c"], "flow_m3_s": flow["q"]}).to_csv(out/"minimal_oxygen.csv",index=False)
    save_json(out/"results.json",result)
    print(json.dumps(result,ensure_ascii=False),flush=True)


def select_components(x, y, groups) -> tuple[int, list[dict]]:
    cv = GroupKFold(n_splits=3)
    rows = []
    # A fixed training-fold target scale makes the two gas errors comparable
    # without fitting any target scale on the held-out heat.
    for components in CONFIG["pls_components_candidates"]:
        fold_scores = []
        for train, valid in cv.split(x, y, groups):
            model = fit_pls(x[train], y[train], components)
            prediction = np.maximum(model.predict(x[valid]), 0)
            scale = np.maximum(y[train].std(axis=0,ddof=1), .01)
            per_heat = []
            for heat in np.unique(groups[valid]):
                mask = groups[valid] == heat
                per_heat.append(np.mean(np.abs(prediction[mask]-y[valid][mask])/scale))
            fold_scores.extend(per_heat)
        rows.append({"components":components,"inner_macro_scaled_mae":float(np.mean(fold_scores))})
    best = min(rows,key=lambda r:(r["inner_macro_scaled_mae"],r["components"]))
    return best["components"], rows


def evaluate(heats: list[dict], out: Path, horizons: list[float]) -> None:
    started = time.perf_counter()
    features = feature_sets(heats)
    results, predictions, choices = [], [], []
    for horizon in horizons:
        x, y, groups, origins = dataset(heats,features,horizon)
        for held in np.unique(groups):
            fold_start = time.perf_counter()
            test = groups == held
            train = ~test
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                components, inner = select_components(x[train],y[train],groups[train])
                pls = fit_pls(x[train],y[train],components)
                linear_prediction = pls.predict(x[test])
                z_train, z_test = pls.transform(x[train]), pls.transform(x[test])
                nonlinear_prediction = np.empty_like(linear_prediction)
                for j in range(2):
                    boost=HistGradientBoostingRegressor(random_state=CONFIG["seed"],**CONFIG["hgb_initial"])
                    boost.fit(z_train,y[train,j])
                    nonlinear_prediction[:,j]=boost.predict(z_test)
            for family, pred in [("dynamic_PLS",linear_prediction),("PLS_scores_HGB",nonlinear_prediction)]:
                for row in metrics(y[test],pred):
                    results.append({"heat":held,"horizon_s":horizon,"model":family,"components":components,**row})
                predictions.append(pd.DataFrame({"heat":held,"horizon_s":horizon,"model":family,
                    "origin_time_s":origins[test],"target_time_s":origins[test]+horizon,
                    "co2_true":y[test,0],"co_true":y[test,1],
                    "co2_pred_raw":pred[:,0],"co_pred_raw":pred[:,1],
                    "co2_pred":np.maximum(pred[:,0],0),"co_pred":np.maximum(pred[:,1],0)}))
            choices.append({"heat":held,"horizon_s":horizon,"components":components,"inner":inner,
                            "warnings":[str(w.message) for w in captured],"seconds":time.perf_counter()-fold_start})
            pd.DataFrame(results).to_csv(out/"per_heat_metrics.csv",index=False)
            save_json(out/"selection_and_runtime.json",choices)
            print(json.dumps({"event":"outer_fold_complete","heat":held,"horizon_s":horizon,
                               "components":components,"seconds":time.perf_counter()-fold_start,
                               "pls":[r for r in results[-4:-2]],"hgb":[r for r in results[-2:]]}),flush=True)
        del x
    pd.concat(predictions,ignore_index=True).to_csv(out/"oof_predictions.csv",index=False)
    table=pd.DataFrame(results)
    macro=table.groupby(["horizon_s","model","gas"],as_index=False)[["mae","rmse","r2"]].mean()
    macro.to_csv(out/"macro_metrics.csv",index=False)
    save_json(out/"run.json",{"status":"complete","elapsed_seconds":time.perf_counter()-started,
              "code_sha256":digest(Path(__file__)),"config_sha256":digest(LOG/"prototype_config.json"),
              "horizons_s":horizons,"scope":"nested heat-group development comparison; not frozen final test",
              "all_outer_heats":sorted({h["heat"] for h in heats if h["heat"]!=CONFIG["blind_heat"]}),
              "blind_labels_used":False})
    print(macro.to_string(index=False),flush=True)


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["minimal","evaluate"])
    parser.add_argument("--output",required=True)
    parser.add_argument("--horizons",nargs="+",type=float,default=[0,20])
    args=parser.parse_args()
    if "/" in args.output or "\\" in args.output or args.output in {".",".."}:
        raise ValueError("Output is a new simple run name under the fixed evidence directory")
    out=LOG/args.output
    out.mkdir(exist_ok=False)
    heats=load_heats()
    with threadpool_limits(limits=CONFIG["threads"]):
        if args.mode=="minimal":
            minimal(heats,out)
        else:
            evaluate(heats,out,args.horizons)


if __name__=="__main__":
    main()
