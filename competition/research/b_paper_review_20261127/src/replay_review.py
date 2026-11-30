"""Replay the manuscript review diagnostics from the project root.

Use the project interpreter with -B. Results are written to a new audit folder.
The published manuscript, its frozen inputs, and previous runs are only read.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PAPER = ROOT / "competition/paper/full10_first_draft_20261127"
DEEP = ROOT / "competition/research/b_deep5h_20261126"
INTEGRATED = ROOT / "competition/research/b_integrated_20261126"
FULL = ROOT / "competition/src/b/full10"


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def record(paths) -> dict:
    return {str(p.relative_to(ROOT)).replace(chr(92), "/"): digest(p) for p in sorted(set(paths))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="*", help="Script stems. With none, replay all diagnostics.")
    parser.add_argument("--label", required=True, help="New directory name within the review runs folder.")
    args = parser.parse_args()
    if not args.label.replace("_", "").replace("-", "").isalnum():
        parser.error("Use an alphanumeric label, optionally with a hyphen or underscore.")
    programs = {p.stem: p for p in HERE.glob("q*.py")}
    selected = args.runs or sorted(programs)
    if set(selected) - set(programs):
        parser.error("Unknown analysis identifier.")
    out = HERE.parent / "runs" / args.label
    out.mkdir(parents=True, exist_ok=False)
    index = ROOT / "competition/data/derived/B_2026_updated_20261126/index.json"
    raw = [ROOT / row["path"] for row in json.loads(index.read_text(encoding="utf-8"))]
    docs = [PAPER / ("Bapmcm26308942." + ext) for ext in ("docx", "pdf")]
    inputs = [index, *raw, *docs, ROOT / "requirements-modeling.lock.txt",
              DEEP / "results/feature_cache_9e4c9f16556d.npz",
              DEEP / "results/lowrank_blocks_v1/block_metrics.csv",
              DEEP / "results/ablation_v1/macro_metrics.csv",
              INTEGRATED / "results/full_v1/choices.json"]
    inputs.extend((DEEP / "results/gain_natural_v1").glob("natural_*.npz"))
    inputs.extend((DEEP / "src").glob("*.py"))
    inputs.extend((INTEGRATED / "src").glob("*.py"))
    inputs.extend(FULL.glob("*.py"))
    environment = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
                   "OPENBLAS_NUM_THREADS": "2", "OMP_NUM_THREADS": "2"}
    scripts = list(HERE.glob("*.py"))
    manifest = {
        "python": sys.executable, "version": platform.python_version(),
        "packages": {k: importlib.metadata.version(k) for k in ("numpy", "scipy", "pandas", "scikit-learn", "threadpoolctl")},
        "started_utc": datetime.now(timezone.utc).isoformat(), "working_directory": str(ROOT),
        "inputs": record(inputs), "scripts": record(scripts), "tasks": [],
        "scope": "Current ten-heat developmental manuscript review. Logs include adverse results. Each outer test omits the stated target heat from fitting."
    }
    for name in selected:
        variants = (("hgb",), ("pls",)) if name == "q3_dense_spectrum" else (((), ("--oxygen",)) if name == "q2_clock_comparison" else ((),))
        for variant in variants:
            suffix = "_" + variant[0].strip("-") if variant else ""
            path = out / (name + suffix + ".txt")
            command = [sys.executable, "-B", "-u", str(programs[name]), *variant]
            before = time.perf_counter()
            with path.open("w", encoding="utf-8") as stream:
                result = subprocess.run(command, cwd=ROOT, env=environment, stdout=stream,
                                        stderr=subprocess.STDOUT, check=False)
            task = {"analysis": name, "command": command, "returncode": result.returncode,
                    "elapsed_s": time.perf_counter() - before, "log": path.name, "sha256": digest(path)}
            manifest["tasks"].append(task)
            manifest["paper_integrity"] = record(docs)
            manifest["last_check_utc"] = datetime.now(timezone.utc).isoformat()
            (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            print(name + suffix, result.returncode, round(task["elapsed_s"], 1), flush=True)
            if result.returncode:
                raise SystemExit(result.returncode)
    if any(manifest["inputs"][p] != value for p, value in manifest["paper_integrity"].items()):
        raise RuntimeError("Manuscript hash changed during review replay.")


if __name__ == "__main__":
    main()
