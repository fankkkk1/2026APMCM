"""Fixed elapsed-time controls, keeping all declared inputs and both supports.

No time normalization by a heat's future endpoint, no tuning, no winner selection.
The oxygen replay checks numerical equivalence to the earlier accepted baseline.
"""
import argparse
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from common import (ROOT, STAGE, HGB, cache_data, begin, paired, fit_hgb,
                    append_predictions, export_predictions, save, digest)


def banks(d):
    c = (d["C"][:, None] / 1000).astype(np.float32)
    t = (d["t"][:, None] / 1000).astype(np.float32)
    return {"oxygen": c, "elapsed_time": t, "oxygen_elapsed_time": np.column_stack([c, t])}


def evaluate(d, out, config=None):
    started = time.perf_counter()
    matrices = banks(d)
    frames, ledger = [], []
    for protocol, common_support in [("full_H0", False), ("common_H0", True)]:
        origin, target = paired(d, 0, common_support)
        assert np.array_equal(origin, target)
        groups = d["g"][target]
        for name, values in matrices.items():
            xx = values[origin]
            for held in np.unique(groups):
                test = groups == held
                train = ~test
                prediction = fit_hgb(xx[train], d["y"][target[train]], xx[test], config=config)
                append_predictions(frames, d, target[test], prediction, origin=origin[test],
                    study="elapsed_time_controls", protocol=protocol, model=name, horizon_s=0)
                ledger.append(dict(protocol=protocol, model=name, outer_held=held,
                    source_heats=list(np.unique(groups[train])), training_rows=int(train.sum()),
                    test_rows=int(test.sum()), features=values.shape[1],
                    input_order=["C/1000"] if name=="oxygen" else ["t/1000"] if name=="elapsed_time" else ["C/1000", "t/1000"]))
            print(dict(event="elapsed_baseline", protocol=protocol, model=name,
                       seconds=time.perf_counter()-started), flush=True)
    export_predictions(out, frames)
    save(out / "fit_ledger.json", ledger)
    return dict(seconds=time.perf_counter()-started, scalar_fits=2*len(ledger),
                config={**HGB, **(config or {})}, input_names=list(matrices))


def compare_oxygen(out):
    current = pd.read_csv(out / "predictions.csv")
    current = current[current.model == "oxygen"]
    previous_path = STAGE / "results/ablation_v1/predictions.csv"
    previous = pd.read_csv(previous_path)
    previous = previous[(previous.model == "oxygen") & previous.protocol.isin(["full_H0", "common_H0"])]
    keys = ["protocol", "heat", "gas", "target_time_s"]
    joined = current.merge(previous, on=keys, how="outer", validate="one_to_one", indicator=True,
                           suffixes=("_new", "_old"))
    assert (joined._merge == "both").all()
    delta = float(np.max(abs(joined.prediction_raw_new-joined.prediction_raw_old)))
    assert delta <= 1e-10
    save(out / "oxygen_replay.json", dict(status="PASS", rows=len(joined),
        maximum_absolute_difference=delta, original_path=str(previous_path.relative_to(ROOT)),
        original_sha256=digest(previous_path), interpretation="Same baseline replay, not an independent replicate"))


def main(mode, name):
    out = begin(name, dict(study="Elapsed-time baseline delta F", mode=mode,
        no_tuning=True, supports=["full_H0", "common_H0"], model_family="Same fixed HGB"))
    d = cache_data()
    if mode == "minimal":
        take = np.isin(d["g"], ["6B03205", "6B03206", "6C02057", "6C02059"]) & (d["t"] <= 180)
        d = {k: v[take] for k, v in d.items()}
    with threadpool_limits(limits=4):
        result = evaluate(d, out, {"max_iter": 20} if mode == "minimal" else None)
    if mode == "evaluate":
        compare_oxygen(out)
    save(out / "run.json", dict(status="complete", mode=mode, source_sha256=digest(__file__),
        **result, independent_heat_count=len(np.unique(d["g"])),
        limits="Developmental fixed predictive comparison; no causal effect, final-test status or input winner inferred."))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["minimal", "evaluate"])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    main(args.mode, args.output)
