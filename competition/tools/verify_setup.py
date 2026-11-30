"""Recheck the prepared competition tools without installing or uploading anything."""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from datetime import UTC, datetime

import pymupdf as fitz
from build_templates import SKILL
from docx import Document
from submission import (
    ROOT,
    docx_probe,
    make_support,
    pdf_probe,
    read_json,
    sha256,
    support_entries,
    write_json,
)

PROJECT = ROOT.parent
VALIDATION = ROOT / "validation"


def main():
    VALIDATION.mkdir(exist_ok=True)
    logs = VALIDATION / "logs"
    logs.mkdir(exist_ok=True)
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["TEMP"] = environment["TMP"] = str(VALIDATION)
    environment["PATH"] = (
        str(PROJECT / ".venv/Lib/site-packages/pypandoc/files")
        + os.pathsep
        + environment["PATH"]
    )
    commands = []

    def run(label, args, expected=0):
        result = subprocess.run(
            [sys.executable, *map(str, args)],
            cwd=PROJECT,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        (logs / f"{label}.txt").write_text(
            result.stdout + result.stderr, encoding="utf-8"
        )
        commands.append(
            {
                "label": label,
                "command": [sys.executable, *map(str, args)],
                "exit_code": result.returncode,
                "expected": expected,
            }
        )
        print(f"{label}: exit {result.returncode}", flush=True)
        acceptable = (expected,) if isinstance(expected, int) else expected
        if result.returncode not in acceptable:
            raise RuntimeError(f"{label} failed; inspect validation/logs/{label}.txt")

    run("pip_check", ["-m", "pip", "check"])
    run("ruff", ["-m", "ruff", "check", "competition/tools", "competition/tests"])
    run(
        "pytest",
        [
            "-m",
            "pytest",
            "competition/tests",
            "-q",
            "--basetemp",
            "competition/validation/pytest-tmp",
            "--junitxml",
            "competition/validation/pytest.xml",
        ],
    )
    scripts = SKILL / "tools/docx/scripts"
    run("docx_check_env", [scripts / "check_env.py"])
    run("docx_self_check", [scripts / "self_check.py"])
    artifacts = [
        (
            ROOT / "templates/APMCM_English_Working_Template.docx",
            VALIDATION / "APMCM_English_Working_Template.pdf",
            "[TEAM_ID]",
        ),
        (
            ROOT / "templates/AI_Usage_Working_Template.docx",
            VALIDATION / "AI_Usage_Working_Template.pdf",
            "[TEAM_ID]",
        ),
        (
            VALIDATION / "smoke/synthetic_export_test.docx",
            VALIDATION / "smoke/synthetic_export_test.pdf",
            "apmcm2699999",
        ),
    ]
    documents = []
    for index, (source, output, team) in enumerate(artifacts, 1):
        run(f"ooxml_{index}", [scripts / "office/validate.py", source])
        binding = read_json(output.with_suffix(".export.json"))
        if binding["source_sha256"] != sha256(source) or binding[
            "pdf_sha256"
        ] != sha256(output):
            raise ValueError(
                "DOCX/PDF export binding is stale; re-export the changed artifact"
            )
        native = docx_probe(source, [])
        rendered = pdf_probe(output, [], team, paper=index != 2)
        expected = "unfinished placeholder or synthetic-test marker"
        if native["issues"] != [expected] or rendered["issues"] != [expected]:
            raise ValueError(
                f"Unexpected fixture issues: {native['issues']}, {rendered['issues']}"
            )
        with fitz.open(output) as pdf:
            for i, page in enumerate(pdf):
                preview = output.with_name(output.stem + f"-page-{i + 1}.png")
                page.get_pixmap(matrix=fitz.Matrix(1.3, 1.3)).save(preview)
        documents.append(
            {
                "docx": source.relative_to(PROJECT).as_posix(),
                "docx_sha256": sha256(source),
                "pdf": output.relative_to(PROJECT).as_posix(),
                "pdf_sha256": sha256(output),
                "pages": rendered["pages"],
                "native_equations": native["native_equations"],
                "tables": native["tables"],
                "images": native["images"],
                "word_version": binding["word_version"],
                "expected_non_submission_markers_detected": True,
            }
        )
    smoke = VALIDATION / "smoke"
    run("synthetic_arithmetic", [smoke / "src/arithmetic.py"])
    with (smoke / "results/values.csv").open(encoding="utf-8", newline="") as stream:
        values = list(csv.reader(stream))
    table = [
        [cell.text for cell in row.cells]
        for row in Document(artifacts[2][0]).tables[0].rows
    ]
    if values[1:] != table[1:]:
        raise ValueError(
            "Synthetic result table does not match actual arithmetic output"
        )
    cfg = {
        "support_files": ["src/arithmetic.py", "results/values.csv"],
        "own_code": True,
    }
    entries = support_entries(smoke, cfg, [])
    support = smoke / "synthetic_support.zip"
    if not support.exists():
        zipped = make_support(smoke, entries, support)
    else:
        with zipfile.ZipFile(support) as archive:
            if archive.testzip() or set(archive.namelist()) != {
                e["path"] for e in entries
            } | {"MANIFEST.sha256.json"}:
                raise ValueError("Existing synthetic ZIP contents changed")
            for entry in entries:
                import hashlib

                if (
                    hashlib.sha256(archive.read(entry["path"])).hexdigest()
                    != entry["sha256"]
                ):
                    raise ValueError(
                        "Existing synthetic ZIP no longer matches its sources"
                    )
        zipped = {
            "sha256": sha256(support),
            "files": len(entries),
            "extraction_verified_on_creation": True,
        }
    run("formal_readiness", [ROOT / "tools/submission.py", "preflight"], expected=(0, 2))
    readiness = read_json(ROOT / "submission/preflight.json")
    previous = read_json(PROJECT / "setup_validation/environment_check.json")
    if previous["status"] != "PASS":
        raise ValueError("Previously verified modeling environment is not PASS")
    suites = ET.parse(VALIDATION / "pytest.xml").getroot()
    count = sum(
        int(suite.attrib.get("tests", "0")) for suite in suites.iter("testsuite")
    )
    report = {
        "status": "PASS",
        "scope": "precompetition_environment_and_synthetic_pipeline_only",
        "checked_at": datetime.now(UTC).isoformat(),
        "new_software_installed": False,
        "commands": commands,
        "unit_tests": count,
        "documents": documents,
        "support_smoke": zipped,
        "modeling_environment_report": "setup_validation/environment_check.json",
        "modeling_environment_checks": len(previous["checks"]),
        "formal_readiness": readiness["status"],
        "formal_blockers": len(readiness["blockers"]),
        "uploaded": False,
        "formal_stage_independent_QA": "not applicable to environment setup; required for future real modeling/programming/paper stages",
        "source_sha256": {
            p.relative_to(PROJECT).as_posix(): sha256(p)
            for folder in (ROOT / "tools", ROOT / "tests")
            for p in folder.glob("*.py")
        },
    }
    write_json(VALIDATION / "setup_report.json", report)
    print(
        json.dumps(
            {
                "setup_status": "PASS",
                "unit_tests": count,
                "formal_readiness": readiness["status"],
                "report": str(VALIDATION / "setup_report.json"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
