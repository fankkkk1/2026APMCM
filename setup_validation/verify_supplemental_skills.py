"""Record provenance and verify explicitly authorized skill additions.

No software is downloaded or installed by this script. Bundled Python helpers
are checked with --help only; this is not an assessment of modeling quality.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "setup_validation" / "skill_supplements_20261117"
ARTIFACTS = ROOT / "setup_validation" / "artifacts" / "skill_supplements"
SKILLS = Path.home() / ".codex" / "skills"
EXPECTED = {
    "scientific-critical-thinking",
    "scientific-brainstorming",
    "matlab-solve-optimization",
    "matlab-use-symbolic-math",
    "matlab-read-documentation",
}


def preserve_bytes(destination: Path, content: bytes) -> None:
    """Add notices/metadata once, refusing to replace different existing data."""
    if destination.exists():
        assert destination.read_bytes() == content, str(destination)
    else:
        with destination.open("xb") as handle:
            handle.write(content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--group", choices=("modeling", "programming", "writing"), default="modeling"
    )
    arguments = parser.parse_args()
    records = RECORDS
    artifacts = ARTIFACTS
    expected = EXPECTED
    if arguments.group == "programming":
        records = ROOT / "setup_validation" / "programming_skill_supplements_20261117"
        artifacts = ROOT / "setup_validation" / "artifacts" / "programming_skill_supplements"
        expected = {
            "python-testing-patterns",
            "python-performance-optimization",
            "matlab-review-code",
            "matlab-debug-code",
            "matlab-write-tests",
            "matlab-optimize-performance",
        }
    elif arguments.group == "writing":
        records = ROOT / "setup_validation" / "writing_skill_supplements_20261117"
        artifacts = ROOT / "setup_validation" / "artifacts" / "writing_skill_supplements"
        expected = {
            "scientific-writing",
            "citation-management",
            "paper-polish",
            "pre-submission-reviewer",
        }
    paths = json.loads(
        (ROOT / "setup_validation" / "environment_paths.json").read_text(
            encoding="utf-8"
        )
    )
    assert Path(sys.executable).resolve() == Path(paths["python"]).resolve()
    manifest = json.loads(
        (records / "source_manifest.json").read_text(encoding="utf-8")
    )
    entries = [entry for source in manifest["sources"] for entry in source["skills"]]
    assert {entry["name"] for entry in entries} == expected
    artifacts.mkdir(parents=True, exist_ok=True)
    report = {
        "checked_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "interpreter": sys.executable,
        "group": arguments.group,
        "scope": "Pinned file integrity, skill metadata, licenses, and Python CLI help.",
        "skills": [],
        "helper_checks": [],
        "matlab_mcp": "Not installed; native MATLAB -batch smoke tests are recorded separately.",
    }
    if arguments.group == "writing":
        report["optional_dependencies"] = {
            "requests": importlib.util.find_spec("requests") is not None,
            "scholarly": importlib.util.find_spec("scholarly") is not None,
            "note": "Google Scholar scraping is optional; no dependencies are installed by this check.",
        }

    for source in manifest["sources"]:
        license_file = ROOT / source["license"]["local_file"]
        license_content = license_file.read_bytes()
        assert (
            hashlib.sha256(license_content).hexdigest() == source["license"]["sha256"]
        )
        for entry in source["skills"]:
            installed = SKILLS / entry["name"]
            result = {
                "name": entry["name"],
                "directory": str(installed),
                "status": "FAIL",
            }
            try:
                assert installed.is_dir(), str(installed)
                verified = []
                for file_record in entry["files"]:
                    candidate = installed / file_record["path"]
                    assert candidate.is_file() and not candidate.is_symlink(), str(
                        candidate
                    )
                    data = candidate.read_bytes()
                    git_blob = hashlib.sha1(
                        b"blob " + str(len(data)).encode("ascii") + b"\0" + data
                    ).hexdigest()
                    assert git_blob == file_record["git_blob_sha"], str(candidate)
                    if candidate.suffix == ".py":
                        ast.parse(data.decode("utf-8"), filename=str(candidate))
                    verified.append(
                        {
                            "path": file_record["path"],
                            "sha256": hashlib.sha256(data).hexdigest(),
                        }
                    )

                skill_data = (installed / "SKILL.md").read_bytes()
                assert (
                    hashlib.sha256(skill_data).hexdigest() == entry["skill_md_sha256"]
                )
                skill_text = skill_data.decode("utf-8")
                parts = skill_text.split("---", 2)
                assert len(parts) == 3 and not parts[0].strip()
                metadata = yaml.safe_load(parts[1])
                assert metadata["name"] == entry["name"]
                assert (
                    isinstance(metadata["description"], str)
                    and metadata["description"].strip()
                )
                for reference in set(
                    re.findall(r"references/[A-Za-z0-9_./+-]+\.md", skill_text)
                ):
                    assert (installed / reference).is_file(), reference

                provenance = {
                    "repository": entry["repo"],
                    "commit": entry["ref"],
                    "repository_path": entry["path"],
                    "skill_md_sha256": entry["skill_md_sha256"],
                    "upstream_files": verified,
                    "license_sha256": source["license"]["sha256"],
                }
                preserve_bytes(installed / "UPSTREAM_LICENSE.txt", license_content)
                preserve_bytes(
                    installed / "INSTALLATION_SOURCE.json",
                    (
                        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n"
                    ).encode("utf-8"),
                )
                result.update(
                    status="PASS",
                    version=str(
                        metadata.get("metadata", {}).get("version", "unspecified")
                    ),
                    repository=entry["repo"],
                    commit=entry["ref"],
                    verified_file_count=len(verified),
                    skill_md_sha256=entry["skill_md_sha256"],
                    declared_license=metadata.get("license", "unspecified"),
                    files=verified,
                )
            except (
                AssertionError,
                KeyError,
                OSError,
                SyntaxError,
                TypeError,
                ValueError,
                yaml.YAMLError,
            ) as error:
                result["error"] = f"{type(error).__name__}: {error}"
            report["skills"].append(result)

    helper_scripts = []
    if "scientific-brainstorming" in expected:
        helper_scripts.extend(
            ("scientific-brainstorming", name)
            for name in ("session_scaffold.py", "validate_register.py", "evaluate_matrix.py")
        )
    if arguments.group == "writing":
        for skill_name in ("scientific-writing", "citation-management"):
            helper_scripts.extend(
                (skill_name, path.name)
                for path in sorted((SKILLS / skill_name / "scripts").glob("*.py"))
                if path.name not in ("_common.py", "search_google_scholar.py")
            )
    for skill_name, script_name in helper_scripts:
        script = SKILLS / skill_name / "scripts" / script_name
        result = {"skill": skill_name, "script": script_name, "status": "FAIL"}
        try:
            process = subprocess.run(
                [sys.executable, "-X", "utf8", str(script), "--help"],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
                cwd=artifacts,
                env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
            )
            (artifacts / f"{script.stem}_help.log").write_text(
                process.stdout + process.stderr, encoding="utf-8"
            )
            assert process.returncode == 0, process.stderr
            assert "usage:" in process.stdout.lower()
            result.update(status="PASS", exit_code=process.returncode)
        except (
            AssertionError,
            OSError,
            UnicodeError,
            subprocess.SubprocessError,
        ) as error:
            result["error"] = f"{type(error).__name__}: {error}"
        report["helper_checks"].append(result)

    report["status"] = (
        "PASS"
        if all(
            item["status"] == "PASS"
            for item in report["skills"] + report["helper_checks"]
        )
        else "FAIL"
    )
    output = records / "supplemental_skill_check.json"
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": report["status"],
                "skills": [
                    {
                        key: item.get(key)
                        for key in ("name", "status", "verified_file_count", "error")
                    }
                    for item in report["skills"]
                ],
                "helper_checks": report["helper_checks"],
                "report": str(output),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
