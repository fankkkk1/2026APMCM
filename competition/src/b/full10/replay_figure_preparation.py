"""Verify saved base figure data by a current-source isolated replay.

This is a new replay, not a reconstructed historical source snapshot.
No saved scientific input, figure, model, or report is overwritten.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.io import loadmat
import prepare_figures as p
from refinement_common import ROOT, LOG, save, digest


def main():
    dest = LOG / "qa/base_preparation_replay"
    dest.mkdir(exist_ok=False)
    original_data = p.DATA
    p.DATA = dest / "data"
    p.FIG = dest / "figures"
    contracts = []
    p.contract = lambda *args: contracts.append(args[0])
    p.save = lambda path, value: save(dest / "preparation_run.json", value)
    p.prepare_base()
    checks = []
    for f in sorted(p.DATA.iterdir()):
        old = original_data / f.name
        if f.suffix == ".mat":
            a, b = loadmat(f), loadmat(old)
            keys = sorted(k for k in a if not k.startswith("__"))
            assert keys == sorted(k for k in b if not k.startswith("__"))
            for k in keys:
                np.testing.assert_array_equal(a[k], b[k])
            check = dict(variables=keys, comparison="Exact array equality; MAT timestamp header excluded")
        else:
            a, b = pd.read_csv(f), pd.read_csv(old)
            pd.testing.assert_frame_equal(a, b, check_exact=True)
            check = dict(rows=len(a), columns=list(a), comparison="Exact parsed frame equality")
        checks.append(dict(saved_path=old.relative_to(ROOT).as_posix(),
                           saved_sha256=digest(old), replay_path=f.relative_to(ROOT).as_posix(),
                           replay_sha256=digest(f), **check))
    receipt = dict(status="PASS", method="Current prepare_base replay with output destinations redirected; same input reads and numerical code. Per-figure contract writes suppressed; no original figures or records overwritten.",
                   script_sha256=digest(__file__), preparation_source=dict(path="competition/src/b/full10/prepare_figures.py", sha256=digest(p.__file__)),
                   historical_execution_sha256="18f1cc2a461454324957611ea8777760da4112431c9175f10a0d9804a4dedd06",
                   historical_source_status="Not retained as an exact source snapshot. This receipt verifies current reproducibility and saved data; it does not relabel the current source as that historical execution.",
                   contracts=contracts, data_checks=checks)
    save(LOG / "qa/base_preparation_replay.json", receipt)
    print({"status": "PASS", "base_contracts": len(contracts), "figure_input_files": len(checks)}, flush=True)


if __name__ == "__main__":
    main()
