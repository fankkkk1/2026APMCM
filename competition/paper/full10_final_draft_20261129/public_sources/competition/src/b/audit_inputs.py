"""Read official XLSB inputs without changing them, using the installed Excel.

Run from project root with .venv/Scripts/python.exe -X utf8.
No installation, plotting, model fitting, or modification of source workbooks.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import win32com.client

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "competition/data/raw/B_2026/Data"
OUT = ROOT / "competition/data/derived/B_2026"
LOG = ROOT / "competition/logs/repro/b_preparation_20261126"


def sha256(path: Path) -> str:
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def run_lengths(x: np.ndarray) -> list[int]:
    split = np.flatnonzero(np.r_[True, x[1:] != x[:-1], True])
    return np.diff(split).tolist()


def describe(x: np.ndarray) -> dict:
    f = x[np.isfinite(x)]
    return {
        "count": int(x.size), "nonfinite": int((~np.isfinite(x)).sum()),
        "negative": int((x < 0).sum()), "zero": int((x == 0).sum()),
        "quantiles": np.quantile(f, [0, .01, .05, .25, .5, .75, .95, .99, 1]).tolist() if f.size else [],
    }


def main() -> None:
    start = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    LOG.mkdir(parents=True, exist_ok=True)
    inputs = sorted(RAW.glob("*.xlsb"), key=lambda p: int(re.search(r"Attachment (\d+)", p.name)[1]))
    if len(inputs) != 10:
        raise ValueError(f"Expected all ten heats, received {len(inputs)}")
    excel = win32com.client.DispatchEx("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False
    excel.AskToUpdateLinks = False
    excel.AutomationSecurity = 3
    # Preserve cached values even if an input later contains formulas.
    dummy = excel.Workbooks.Add()
    excel.Calculation = -4135  # xlCalculationManual
    excel.CalculateBeforeSave = False
    summaries, index, compact = [], [], []
    try:
        for path in inputs:
            book = None
            try:
                book = excel.Workbooks.Open(str(path), UpdateLinks=0, ReadOnly=True)
                if book.Worksheets.Count != 1:
                    raise ValueError(f"Unexpected worksheets: {path.name}")
                sheet = book.Worksheets(1)
                used = sheet.UsedRange
                nr, nc = used.Rows.Count, used.Columns.Count
                if used.Row != 1 or used.Column != 1 or nc != 2051:
                    raise ValueError(f"Unexpected used range: {nr} x {nc}")
                headers = list(sheet.Range(sheet.Cells(1, 1), sheet.Cells(1, nc)).Value2[0])
                if headers[0] not in {"Sequence", "序列Sequence"} or headers[-3] not in {"Cumulative oxygen consumption", "YQXH"} or headers[-2:] != ["CO₂ concentration", "CO concentration"]:
                    raise ValueError(f"Unexpected header semantics: {headers[-3:]}")
                matrix = np.empty((nr-1, nc), dtype=np.float64)
                for first in range(2, nr+1, 128):
                    last = min(first+127, nr)
                    block = sheet.Range(sheet.Cells(first, 1), sheet.Cells(last, nc)).Value2
                    matrix[first-2:last-1] = np.asarray(block, dtype=np.float64)
                heat = str(sheet.Name)
                wave = np.asarray(headers[1:-3], dtype=float)
                seq, spec = matrix[:, 0], matrix[:, 1:-3]
                oxygen, gas = matrix[:, -3], matrix[:, -2:]
                if wave.shape != (2047,) or not np.all(np.diff(wave) > 0):
                    raise ValueError("Wavelength ordering / number mismatch")
                if not np.array_equal(seq, np.arange(1, len(seq)+1)):
                    raise ValueError("Sequence contains gaps, duplicates, or unexpected origin")
                ts = (seq-1) * 0.5
                out = OUT / f"heat_{heat}.npz"
                np.savez_compressed(out, sequence=seq, time_s=ts, wavelength_nm=wave,
                                    intensity=spec, oxygen_m3=oxygen, co2_m3_s=gas[:,0], co_m3_s=gas[:,1])
                delta = np.diff(oxygen)
                gas_info = []
                for j, label in enumerate(["co2", "co"]):
                    values = gas[:,j]
                    nz = np.flatnonzero(values != 0)
                    lengths = run_lengths(values)
                    gas_info.append({"name":label, **describe(values), "unique":int(np.unique(values).size),
                                     "first_nonzero_index":int(nz[0]) if nz.size else None,
                                     "last_nonzero_index":int(nz[-1]) if nz.size else None,
                                     "same_as_previous_fraction":float(np.mean(np.diff(values)==0)),
                                     "constant_run_samples_q50_q95_max":np.quantile(lengths,[.5,.95,1]).tolist()})
                summary = {"attachment":int(re.search(r"Attachment (\d+)",path.name)[1]), "heat":heat,
                           "source":str(path.relative_to(ROOT)),"source_sha256":sha256(path),
                           "sheet":heat,"sequence_header_original":headers[0],"oxygen_header_original":headers[-3],"used_range":[nr,nc],"data_shape":list(matrix.shape),
                           "sample_interval_s":0.5,"recorded_span_s":float(ts[-1]),
                           "first_sequence":float(seq[0]),"last_sequence":float(seq[-1]),
                           "wavelength_count":len(wave),"wavelength_first_nm":float(wave[0]),
                           "wavelength_last_nm":float(wave[-1]),"wavelength_step_quantiles_nm":np.quantile(np.diff(wave),[0,.5,1]).tolist(),
                           "spectral":describe(spec),"first_three_spectral_columns_equal":bool(np.array_equal(spec[:,0],spec[:,1]) and np.array_equal(spec[:,1],spec[:,2])),
                           "fully_duplicate_spectral_rows":int(spec.shape[0]-np.unique(spec,axis=0).shape[0]),
                           "oxygen":describe(oxygen),"oxygen_first_m3":float(oxygen[0]),"oxygen_last_m3":float(oxygen[-1]),
                           "oxygen_decrease_count":int((delta<0).sum()),"oxygen_step":describe(delta),
                           "gas":gas_info,"first_data_row":matrix[0,[0,1,2,3,nc-3,nc-2,nc-1]].tolist(),
                           "last_data_row":matrix[-1,[0,1,2,3,nc-3,nc-2,nc-1]].tolist(),
                           "derived":str(out.relative_to(ROOT)),"derived_sha256":sha256(out)}
                summaries.append(summary)
                index.append({"heat":heat,"attachment":summary["attachment"],"path":str(out.relative_to(ROOT)),"sha256":summary["derived_sha256"]})
                compact.append(pd.DataFrame({"attachment":summary["attachment"],"heat":heat,"sequence":seq,"time_s":ts,
                                             "oxygen_m3":oxygen,"co2_m3_s":gas[:,0],"co_m3_s":gas[:,1],
                                             "spectral_mean":spec.mean(axis=1),"spectral_median":np.median(spec,axis=1),
                                             "spectral_p95":np.quantile(spec,.95,axis=1)}))
                print(json.dumps({"heat":heat,"rows":len(seq),"duration_s":ts[-1],"spectral_max":spec.max(),
                                  "oxygen_decreases":summary["oxygen_decrease_count"],
                                  "gas_minmax":[[g["quantiles"][0],g["quantiles"][-1]] for g in gas_info]},ensure_ascii=False),flush=True)
            finally:
                if book is not None:
                    book.Close(SaveChanges=False)
    finally:
        dummy.Close(SaveChanges=False)
        excel.Quit()
    pd.concat(compact,ignore_index=True).to_csv(OUT/"signals_overview.csv",index=False)
    (OUT/"index.json").write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding="utf-8")
    report={"created_at":datetime.now(timezone.utc).isoformat(),"reader":"Microsoft Excel COM, read-only, links disabled, macros disabled",
            "array_order":"time rows; wavelength columns ascending; gas order CO2, CO",
            "time_origin":"first recorded sample = 0 s; absolute start not provided",
            "units_policy":"m3/s follows explicit problem definition; concentration label ambiguity retained; intensity follows problem W/cm2, calibration not independently verified",
            "scope":"input audit only; no outlier deletions, interpolation, or model fits",
            "heats":summaries,"elapsed_seconds":time.perf_counter()-start}
    (LOG/"data_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":"audited","heats":len(summaries),"total_rows":sum(s["data_shape"][0] for s in summaries),"elapsed_seconds":report["elapsed_seconds"]}),flush=True)


if __name__ == "__main__":
    main()
