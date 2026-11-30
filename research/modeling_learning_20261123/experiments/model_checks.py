"""Analytic and constructed synthetic checks for modeling practice.

These examples are educational fixtures, not competition data or scientific
evidence for a particular real-world model. No figures are generated.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import itertools
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import hilbert
from scipy.optimize import Bounds, LinearConstraint, least_squares, linprog, milp
from scipy.stats import bootstrap
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, mean_absolute_percentage_error, r2_score
from sklearn.model_selection import GroupKFold, KFold, TimeSeriesSplit, train_test_split
from sklearn.pipeline import make_pipeline

SEED = 20261123


def linear_sensitivity() -> dict:
    matrix = hilbert(8)
    truth = np.ones(8)
    rhs = matrix @ truth
    left, _, _ = np.linalg.svd(matrix)
    perturbation = 1e-9 * np.linalg.norm(rhs) * left[:, -1]
    changed_rhs = rhs + perturbation
    estimate = np.linalg.solve(matrix, changed_rhs)
    residual = np.linalg.norm(matrix @ estimate - changed_rhs) / np.linalg.norm(changed_rhs)
    input_change = np.linalg.norm(perturbation) / np.linalg.norm(rhs)
    output_change = np.linalg.norm(estimate - truth) / np.linalg.norm(truth)
    condition = np.linalg.cond(matrix)
    assert condition > 1e8 and residual < 1e-12 and output_change > 1e-2
    return dict(condition_number=float(condition), relative_input_change=float(input_change),
                relative_output_change=float(output_change), relative_residual=float(residual),
                interpretation="A sensitive problem can have a tiny solve residual; this does not show the solver solved the perturbed system incorrectly.")


def parameter_identifiability() -> dict:
    x = np.arange(1.0, 11.0)
    y = 6.0 * x
    pairs = np.array([[1.0, 6.0], [2.0, 3.0], [3.0, 2.0]])
    predictions = np.array([a * b * x for a, b in pairs])
    jacobian = np.column_stack((3.0 * x, 2.0 * x))
    fit = least_squares(lambda p: p[0] * p[1] * x - y, x0=[1.0, 1.0])
    assert np.array_equal(predictions[0], predictions[1])
    assert np.linalg.matrix_rank(jacobian) == 1
    assert fit.success and np.isclose(np.prod(fit.x), 6.0, rtol=1e-7)
    return dict(fitted_parameters=fit.x.tolist(), fitted_product=float(np.prod(fit.x)),
                solver_success=bool(fit.success), parameter_pairs=pairs.tolist(),
                jacobian_rank=int(np.linalg.matrix_rank(jacobian)), number_of_parameters=2,
                interpretation="Only the product is identified by these observations; successful fitting does not identify each factor.")


def integer_feasibility() -> dict:
    # Maximize x+y, 2x+2y<=3, x,y in {0,1,2}. Enumeration is the oracle.
    objective = np.array([-1.0, -1.0])
    coefficients = np.array([[2.0, 2.0]])
    rhs = np.array([3.0])
    relaxed = linprog(objective, A_ub=coefficients, b_ub=rhs, bounds=[(0, 2), (0, 2)], method="highs")
    integer = milp(objective, integrality=np.ones(2), bounds=Bounds([0, 0], [2, 2]),
                   constraints=LinearConstraint(coefficients, -np.inf, rhs))
    assert relaxed.success and relaxed.x is not None and relaxed.fun is not None
    assert integer.success and integer.x is not None and integer.fun is not None
    assert np.isfinite(relaxed.x).all() and np.isfinite(integer.x).all()
    feasible = [np.array(p, dtype=float) for p in itertools.product(range(3), repeat=2)
                if np.all(coefficients @ p <= rhs)]
    optimum = min(float(objective @ p) for p in feasible)
    rounded = np.rint(relaxed.x)
    rounded_violation = float(np.maximum(coefficients @ rounded - rhs, 0).max())
    violation = float(np.maximum(coefficients @ integer.x - rhs, 0).max())
    integrality_error = float(np.max(np.abs(integer.x - np.rint(integer.x))))
    assert np.isclose(integer.fun, optimum) and violation <= 1e-8 and integrality_error <= 1e-8
    assert rounded_violation > 0 and np.isclose(relaxed.fun, -1.5)
    infeasible = linprog([1.0], A_ub=[[-1.0]], b_ub=[-1.0], bounds=[(0, 0)], method="highs")
    unbounded = linprog([-1.0], bounds=[(0, None)], method="highs")
    assert infeasible.status == 2 and infeasible.x is None
    assert unbounded.status == 3 and unbounded.x is None
    return dict(relaxed_solution=relaxed.x.tolist(), rounded_solution=rounded.tolist(),
                rounded_constraint_violation=rounded_violation, integer_solution=integer.x.tolist(),
                integer_objective=float(integer.fun), enumeration_objective=optimum,
                integer_status=int(integer.status), integer_message=integer.message,
                max_constraint_violation=violation, integrality_error=integrality_error,
                mip_gap=float(integer.mip_gap), mip_dual_bound=float(integer.mip_dual_bound),
                infeasible_status=int(infeasible.status), unbounded_status=int(unbounded.status))


def ode_accuracy() -> dict:
    grid = np.linspace(0.0, 5.0, 101)
    rhs = lambda t, y: -2.0 * y
    truth = np.exp(-2.0 * grid)
    loose = solve_ivp(rhs, [0, 5], [1.0], t_eval=grid, rtol=1e-3, atol=1e-6)
    tight = solve_ivp(rhs, [0, 5], [1.0], t_eval=grid, rtol=1e-9, atol=1e-12)
    loose_error = float(np.max(np.abs(loose.y[0] - truth)))
    tight_error = float(np.max(np.abs(tight.y[0] - truth)))
    mass = solve_ivp(lambda t, y: [-2.0*y[0], 2.0*y[0]], [0, 5], [1.0, 0.0], t_eval=grid,
                     rtol=1e-8, atol=1e-11)
    conservation_error = float(np.max(np.abs(mass.y.sum(axis=0) - 1.0)))
    assert loose.success and tight.success and mass.success
    assert tight_error < loose_error and tight_error < 1e-8 and conservation_error < 1e-12
    return dict(loose_max_absolute_error=loose_error, tight_max_absolute_error=tight_error,
                loose_function_evaluations=int(loose.nfev), tight_function_evaluations=int(tight.nfev),
                conservation_max_absolute_error=conservation_error,
                interpretation="This analytic example validates the implementation and tolerances here; it does not establish tolerances for every ODE.")


def leakage_simulation() -> dict:
    trials = []
    for trial, child in enumerate(np.random.SeedSequence(SEED).spawn(10)):
        rng = np.random.default_rng(child)
        x = rng.normal(size=(240, 3000))
        y = rng.integers(0, 2, size=240)
        train, test = train_test_split(np.arange(len(y)), test_size=0.4, random_state=trial, stratify=y)
        selected = SelectKBest(f_classif, k=40).fit_transform(x, y)  # Intentionally wrong.
        leaky = LogisticRegression(solver="liblinear", max_iter=500, random_state=SEED)
        leaky.fit(selected[train], y[train])
        pipeline = make_pipeline(SelectKBest(f_classif, k=40),
                                 LogisticRegression(solver="liblinear", max_iter=500, random_state=SEED))
        pipeline.fit(x[train], y[train])
        scores = f_classif(x[train], y[train])[0]
        assert np.allclose(pipeline[0].scores_, scores)
        trials.append(dict(trial=trial, leaky_accuracy=float(accuracy_score(y[test], leaky.predict(selected[test]))),
                           train_only_accuracy=float(accuracy_score(y[test], pipeline.predict(x[test])))))
    return dict(root_seed=SEED, independent_synthetic_trials=10, samples=240, features=3000,
                true_feature_target_dependence="none by construction",
                leaky_mean_accuracy=float(np.mean([r["leaky_accuracy"] for r in trials])),
                train_only_mean_accuracy=float(np.mean([r["train_only_accuracy"] for r in trials])),
                trials=trials, interpretation="Illustration of selection leakage, not a universal performance estimate or a contest-model comparison.")


def splitting_contracts() -> dict:
    groups = np.repeat(np.arange(12), 5)
    samples = np.arange(groups.size)[:, None]
    ordinary_overlap = []
    for train, test in KFold(n_splits=3, shuffle=True, random_state=SEED).split(samples):
        ordinary_overlap.append(len(set(groups[train]) & set(groups[test])))
    grouped_overlap = []
    for train, test in GroupKFold(n_splits=3).split(samples, groups=groups):
        grouped_overlap.append(len(set(groups[train]) & set(groups[test])))
    time_boundaries = []
    for train, test in TimeSeriesSplit(n_splits=3, gap=2).split(samples):
        assert train.max() + 2 < test.min()
        time_boundaries.append(dict(last_train=int(train.max()), first_test=int(test.min())))
    assert max(grouped_overlap) == 0 and max(ordinary_overlap) > 0
    return dict(group_overlap_random_folds=ordinary_overlap, group_overlap_group_folds=grouped_overlap,
                time_split_gap=2, time_boundaries=time_boundaries,
                interpretation="A split must match the target deployment: unseen groups and future observations are distinct generalization questions.")


def random_streams() -> dict:
    repeated = [np.random.default_rng(SEED).integers(0, 2**31, size=8).tolist() for _ in range(3)]
    spawned = [np.random.default_rng(child).integers(0, 2**31, size=8).tolist()
               for child in np.random.SeedSequence(SEED).spawn(3)]
    rerun = [np.random.default_rng(child).integers(0, 2**31, size=8).tolist()
             for child in np.random.SeedSequence(SEED).spawn(3)]
    by_id = {task: np.random.default_rng([task, SEED]).integers(0, 2**31, size=8).tolist() for task in [2, 0, 1]}
    assert repeated[0] == repeated[1] and spawned == rerun
    assert spawned[0] != spawned[1]
    assert by_id[2] == np.random.default_rng([2, SEED]).integers(0, 2**31, size=8).tolist()
    return dict(root_seed=SEED, reusing_seed_per_worker_duplicates=True, spawned_repeatable=True,
                task_id_stable_under_reordering=True, spawned_streams=spawned,
                caveat="This fixed-environment check does not guarantee bitwise compatibility across versions, languages or parallel reductions.")


def bootstrap_units() -> dict:
    group_means = np.linspace(-2.0, 2.0, 10)
    repeated_rows = np.repeat(group_means, 20)
    naive = bootstrap((repeated_rows,), np.mean, n_resamples=4000, method="percentile", rng=SEED)
    grouped = bootstrap((group_means,), np.mean, n_resamples=4000, method="percentile", rng=SEED)
    ratio = float(grouped.standard_error / naive.standard_error)
    assert ratio > 3.0
    return dict(independent_groups=10, repeated_rows_per_group=20, total_rows=200,
                row_bootstrap_standard_error=float(naive.standard_error),
                group_bootstrap_standard_error=float(grouped.standard_error),
                standard_error_ratio=ratio,
                interpretation="Perfectly repeated observations within a group do not create 200 independent units. This example is not a generic coverage validation of percentile bootstrap.")


def sensitivity_interaction() -> dict:
    from SALib.analyze import sobol as analysis
    from SALib.sample import sobol as sampling
    problem = {"num_vars": 2, "names": ["x1", "x2"], "bounds": [[-1, 1], [-1, 1]]}
    design = sampling.sample(problem, 4096, calc_second_order=False, seed=SEED)
    output = design[:, 0] * design[:, 1]
    indices = analysis.analyze(problem, output, calc_second_order=False, seed=SEED)
    first = np.asarray(indices["S1"])
    total = np.asarray(indices["ST"])
    assert design.shape == (4096 * (2 + 2), 2)
    assert np.max(np.abs(first)) < 0.07 and np.max(np.abs(total - 1)) < 0.07
    return dict(assumptions="independent Uniform(-1,1) inputs; f=x1*x2",
                base_sample_size=4096, function_evaluations=int(design.shape[0]),
                baseline=[0, 0], one_at_a_time_effect_at_baseline=[0, 0],
                estimated_first_order=first.tolist(), estimated_total_order=total.tolist(),
                analytic_first_order=[0, 0], analytic_total_order=[1, 1],
                caveat="Local zero effects do not imply global irrelevance. This independent-input Sobol design does not validate correlated-input use.")


def metric_edge_cases() -> dict:
    mape = float(mean_absolute_percentage_error([0, 1, 2], [1, 1, 2]))
    constant_default = float(r2_score([1, 1, 1], [0, 0, 0]))
    with np.errstate(divide="ignore", invalid="ignore"):
        constant_unmasked = float(r2_score([1, 1, 1], [0, 0, 0], force_finite=False))
    negative_r2 = float(r2_score([1, 2, 3], [3, 2, 1]))
    assert np.isfinite(mape) and mape > 1e12
    assert constant_default == 0 and np.isneginf(constant_unmasked) and negative_r2 < 0
    return dict(mape_with_zero_target=mape, constant_target_r2_default=constant_default,
                constant_target_r2_unmasked="-Infinity", negative_r2=negative_r2,
                interpretation="A finite library output is not proof the metric is meaningful for the dataset; define the target and denominator behavior.")


CHECKS = [linear_sensitivity, parameter_identifiability, integer_feasibility, ode_accuracy,
          leakage_simulation, splitting_contracts, random_streams, bootstrap_units,
          sensitivity_interaction, metric_edge_cases]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise SystemExit("Use a fresh output directory; preserve earlier evidence.")
    args.output_dir.mkdir(parents=True)
    record = dict(record_type="synthetic_learning_checks", not_competition_evidence=True,
                  seed=SEED, run_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), python=sys.version,
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  versions={p: importlib.metadata.version(p) for p in ["numpy", "scipy", "pandas", "scikit-learn", "SALib"]}, checks={})
    began = time.perf_counter()
    for check in CHECKS:
        started = time.perf_counter()
        result = check()
        result["elapsed_seconds"] = time.perf_counter() - started
        record["checks"][check.__name__] = result
        print(json.dumps({"check": check.__name__, "status": "PASS", "elapsed_seconds": result["elapsed_seconds"]}), flush=True)
    record["elapsed_seconds"] = time.perf_counter() - began
    record["status"] = "PASS"
    (args.output_dir / "results.json").write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
