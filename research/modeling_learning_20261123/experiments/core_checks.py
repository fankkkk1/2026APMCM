"""Synthetic teaching checks; no contest data, models, plots or conclusions.

Run from the project root using .venv/Scripts/python.exe. The checks demonstrate
failure modes against small, explicit or analytic oracles, not benchmark models.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd


def array_contracts() -> dict:
    reference = np.zeros(3)
    wrong_shape = np.zeros((3, 1))
    broadcast_comparison = bool(np.allclose(wrong_shape, reference))
    guarded_comparison = wrong_shape.shape == reference.shape and broadcast_comparison
    near_zero_default = bool(np.allclose(1e-9, 2e-9))
    near_zero_explicit = bool(np.allclose(1e-9, 2e-9, rtol=1e-5, atol=1e-12))
    assert broadcast_comparison and not guarded_comparison
    assert near_zero_default and not near_zero_explicit
    return dict(
        synthetic=True,
        broadcast_comparison=broadcast_comparison,
        guarded_comparison=guarded_comparison,
        reference_shape=list(reference.shape),
        wrong_shape=list(wrong_shape.shape),
        near_zero_default=near_zero_default,
        near_zero_explicit=near_zero_explicit,
        lesson="Check shape and finiteness before problem-scaled numerical tolerances.",
    )


def merge_contracts() -> dict:
    observations = pd.DataFrame({"id": [1, 2], "value": [10.0, 20.0]})
    metadata = pd.DataFrame({"id": [1, 1, 2], "weight": [0.2, 0.8, 1.0]})
    unchecked = observations.merge(metadata, on="id", how="left")
    try:
        observations.merge(metadata, on="id", how="left", validate="one_to_one")
    except pd.errors.MergeError:
        duplicate_caught = True
    else:
        duplicate_caught = False
    missing_left = pd.DataFrame({"id": [np.nan], "a": [1]})
    missing_right = pd.DataFrame({"id": [np.nan], "b": [2]})
    null_key_rows = len(missing_left.merge(missing_right, on="id"))
    assert len(unchecked) == 3 and len(observations) == 2
    assert duplicate_caught and null_key_rows == 1
    return dict(
        synthetic=True, rows_before=2, rows_after_unchecked=3,
        duplicate_caught=duplicate_caught, matched_null_key_rows=null_key_rows,
        lesson="Specify merge cardinality; review missing keys and unmatched rows explicitly.",
    )


def python_matlab_input(output_dir: Path) -> dict:
    values = np.array([[0.0, 1.0], [1.0, 2.0], [2.0, 3.0], [3.0, 4.0]])
    file = output_dir / "cross_language_input.csv"
    np.savetxt(file, values, delimiter=",", header="time_s,response_m", comments="", fmt="%.17g")
    response = values[:, 1]
    expected = dict(
        synthetic=True, columns=["time_s", "response_m"], shape=[4, 2],
        rows_order="time_s ascending", mean=float(np.mean(response)),
        population_std=float(np.std(response, ddof=0)),
        sample_std=float(np.std(response, ddof=1)),
        input_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
        lesson="Exchange named columns and specify the standard-deviation denominator.",
    )
    assert np.isclose(expected["mean"], 2.5)
    assert not np.isclose(expected["population_std"], expected["sample_std"])
    return expected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise SystemExit("Choose a fresh output directory; prior check evidence is preserved.")
    args.output_dir.mkdir(parents=True)
    started = time.perf_counter()
    results = {
        "record_type": "synthetic_learning_checks",
        "not_competition_evidence": True,
        "run_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "python": sys.version,
        "versions": {p: importlib.metadata.version(p) for p in ["numpy", "pandas", "scipy", "scikit-learn"]},
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "checks": {
            "array_contracts": array_contracts(),
            "merge_contracts": merge_contracts(),
            "python_matlab_input": python_matlab_input(args.output_dir),
        },
    }
    results["elapsed_seconds"] = time.perf_counter() - started
    (args.output_dir / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
