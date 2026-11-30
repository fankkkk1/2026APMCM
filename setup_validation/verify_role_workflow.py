"""Verify existing Python -> MATLAB -> DOCX -> PDF tools, without installations."""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SKILL = Path.home() / ".codex/skills/math-modeling"
OUT = ROOT / "setup_validation/artifacts/roles"
REPORT = {
    "scope": "Synthetic role environment smoke checks; no competition results or formal stage gates",
    "software_installed_or_upgraded": False,
    "commands": [],
}


def main():
    assert (
        Path(sys.executable).resolve() == (ROOT / ".venv/Scripts/python.exe").resolve()
    )
    OUT.mkdir(parents=True, exist_ok=True)
    paths = json.loads(
        (ROOT / "setup_validation/environment_paths.json").read_text(encoding="utf-8")
    )
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    # TeX Live's Windows Perl does not recognize the host's C.UTF-8 locale.
    env.update(LC_ALL="C", LC_CTYPE="C", LANG="C")
    prefixes = [ROOT / ".venv/Scripts"] + [
        Path(paths[key]).parent
        for key in ("pandoc", "xelatex", "matlab", "pdftoppm", "pdfimages")
    ]
    env["PATH"] = os.pathsep.join(map(str, prefixes)) + os.pathsep + env.get("PATH", "")

    def run(label, command, timeout=180):
        completed = subprocess.run(
            list(map(str, command)),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        (OUT / f"{label}.log").write_text(
            completed.stdout + completed.stderr, encoding="utf-8"
        )
        REPORT["commands"].append(
            {
                "label": label,
                "command": list(map(str, command)),
                "exit_code": completed.returncode,
            }
        )
        print(f"{label}: exit {completed.returncode}", flush=True)
        if completed.returncode:
            raise RuntimeError(f"{label} failed; see {OUT / (label + '.log')}")

    try:
        run(
            "programming_dependencies",
            [
                sys.executable,
                SKILL / "references/roles/编程手/scripts/check_env.py",
                "--features",
                "data",
                "optimization",
                "integer-optimization",
                "statistics",
                "machine-learning",
                "time-series",
                "graph",
                "image",
                "excel",
            ],
        )
        run(
            "docx_dependencies",
            [sys.executable, SKILL / "tools/docx/scripts/check_env.py"],
        )
        run(
            "docx_self_check",
            [sys.executable, SKILL / "tools/docx/scripts/self_check.py"],
        )
        run(
            "latex_diagnostics",
            [
                sys.executable,
                SKILL / "tools/latex/scripts/latex_paper.py",
                "doctor",
                "--engine",
                "xelatex",
                "--bibliography-backend",
                "biber",
                "--need-pandoc",
            ],
        )
        with (OUT / "python_to_matlab.csv").open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow(["x", "y"])
            writer.writerows((x / 25, (x / 25) ** 2) for x in range(-50, 51))
        run(
            "matlab_workflow",
            [
                paths["matlab"],
                "-batch",
                "addpath('setup_validation'); verify_role_matlab",
            ],
            timeout=240,
        )
        import numpy as np

        values = np.genfromtxt(OUT / "matlab_to_python.csv", delimiter=",", names=True)
        assert len(values) == 101
        np.testing.assert_allclose(values["y"], values["x"] ** 2, atol=1e-12)
        from PIL import Image

        with Image.open(OUT / "matlab_plot.png") as picture:
            REPORT["matlab_png"] = {
                "pixels": picture.size,
                "dpi": picture.info.get("dpi"),
            }
            assert min(picture.info.get("dpi", (0, 0))) >= 299
        REPORT["matlab"] = json.loads(
            (OUT / "matlab_role_check.json").read_text(encoding="utf-8")
        )
        source = OUT / "role_smoke.md"
        source.write_text(
            "# Role Environment Smoke Test\n\nSynthetic data only. No contest conclusions.\n\n$$y=x^2,\\qquad A\\mathbf{x}=\\mathbf{b}$$\n\n![MATLAB-only figure export check](matlab_plot.png)\n",
            encoding="utf-8",
        )
        suffix = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d_%H%M%S")
        docx = OUT / f"role_smoke_{suffix}.docx"
        pdf = docx.with_suffix(".pdf")
        run(
            "native_equation_docx",
            [
                sys.executable,
                SKILL / "tools/docx/scripts/equations.py",
                "generate",
                source,
                "--output",
                docx,
            ],
        )
        run(
            "conversion_binding",
            [
                sys.executable,
                SKILL / "tools/docx/scripts/equations.py",
                "verify-conversion",
                docx,
            ],
        )
        original_docx = docx
        docx = original_docx.with_stem(original_docx.stem + "_compatible")
        pdf = docx.with_suffix(".pdf")
        run(
            "media_package_compatibility",
            [
                sys.executable,
                ROOT / "setup_validation/normalize_docx_media.py",
                original_docx,
                docx,
            ],
        )
        REPORT["package_normalization"] = json.loads(
            docx.with_suffix(".normalization.json").read_text(encoding="utf-8")
        )
        run(
            "ooxml_validation",
            [sys.executable, SKILL / "tools/docx/scripts/office/validate.py", docx],
        )
        from docx import Document

        document = Document(docx)
        assert document.part._element.xpath(".//m:oMath")
        assert len(document.inline_shapes) == 1
        run(
            "word_pdf_export",
            [sys.executable, ROOT / "competition/tools/export_docx.py", docx, pdf],
        )
        import pymupdf

        with pymupdf.open(pdf) as rendered:
            REPORT["pdf_pages"] = len(rendered)
            assert len(rendered) >= 1
            assert "Synthetic data only" in "".join(
                page.get_text() for page in rendered
            )
            rendered[0].get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2)).save(
                OUT / "role_smoke_preview.png"
            )
        REPORT.update(
            status="PASS",
            docx=str(docx.relative_to(ROOT)),
            pdf=str(pdf.relative_to(ROOT)),
            native_omml_equations=True,
            figure_source="setup_validation/verify_role_matlab.m",
            data_roundtrip=True,
        )
    except Exception as error:  # noqa: BLE001 -- record any workflow failure before exiting nonzero
        REPORT.update(status="FAIL", error=f"{type(error).__name__}: {error}")
    REPORT["checked_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    destination = ROOT / "setup_validation/role_workflow_check.json"
    destination.write_text(
        json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": REPORT["status"],
                "error": REPORT.get("error"),
                "report": str(destination),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if REPORT["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
