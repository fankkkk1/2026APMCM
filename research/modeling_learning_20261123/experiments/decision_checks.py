"""Two constructed decision-modeling counterexamples, with no real-world data."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np


def entropy_and_feasibility() -> dict:
    # Positive columns: cost, resource use. Every option exceeds the hard limit.
    matrix = np.array([[10.0, 2.0], [15.0, 2.0], [20.0, 2.0]])
    probabilities = matrix / matrix.sum(axis=0)
    entropy = -(probabilities * np.log(probabilities)).sum(axis=0) / np.log(len(matrix))
    information = 1.0 - entropy
    weights = information / information.sum()
    feasible = matrix[:, 1] <= 1.0
    assert abs(weights[1]) < 1e-12 and not feasible.any()
    return dict(synthetic=True, columns=["cost", "resource_use"], data=matrix.tolist(),
                entropy_weights=weights.tolist(), hard_resource_limit=1.0,
                feasible_alternatives=int(feasible.sum()),
                interpretation="Low dispersion can yield zero entropy weight; it does not remove a mandatory feasibility condition or establish stakeholder importance.")


def units_and_scores() -> dict:
    cost_units = np.array([10.0, 15.0])
    benefit_points = np.array([80.0, 100.0])
    raw_scores = benefit_points - cost_units
    converted_scores = benefit_points - 100.0 * cost_units
    # Explicit dimensionless values and weights preserve unit meaning.
    scale = lambda x: (x-x.min()) / (x.max()-x.min())
    normalized = 0.6 * scale(benefit_points) - 0.4 * scale(cost_units)
    normalized_converted = 0.6 * scale(benefit_points) - 0.4 * scale(100*cost_units)
    assert np.argmax(raw_scores) != np.argmax(converted_scores)
    assert np.allclose(normalized, normalized_converted, rtol=0, atol=1e-14)
    return dict(synthetic=True, raw_best=int(np.argmax(raw_scores)),
                converted_units_best=int(np.argmax(converted_scores)),
                normalized_scores=normalized.tolist(), normalized_converted_scores=normalized_converted.tolist(),
                interpretation="The example confirms invariance under this positive unit conversion, not universal validity of min-max normalization or these preference weights.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-file", type=Path, required=True)
    args = parser.parse_args()
    if args.output_file.exists():
        raise SystemExit("Use a new output file to preserve earlier evidence.")
    args.output_file.parent.mkdir(parents=True, exist_ok=True)
    record = dict(record_type="synthetic_learning_checks", not_competition_evidence=True,
                  run_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  checks=dict(entropy_and_feasibility=entropy_and_feasibility(), units_and_scores=units_and_scores()), status="PASS")
    args.output_file.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
