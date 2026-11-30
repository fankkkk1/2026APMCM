"""Configure existing role tools locally; do not install or upgrade software."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = Path.home() / ".codex/skills/math-modeling"


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    assert (
        Path(sys.executable).resolve() == (ROOT / ".venv/Scripts/python.exe").resolve()
    )
    paths = json.loads(
        (ROOT / "setup_validation/environment_paths.json").read_text(encoding="utf-8")
    )
    directories = [ROOT / ".venv/Scripts"]
    for key in ("pandoc", "xelatex", "matlab", "graphviz"):
        executable = Path(paths[key])
        if not executable.is_file():
            raise FileNotFoundError(f"Configured executable is missing: {key}")
        directories.append(executable.parent)
    for name in ("pdftoppm", "pdfimages"):
        executable = shutil.which(name)
        if executable:
            paths[name] = executable
            directories.append(Path(executable).parent)
    prefixes = list(dict.fromkeys(str(p) for p in directories))
    prefix = os.pathsep.join(prefixes)
    settings_file = ROOT / ".vscode/settings.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    settings.setdefault("terminal.integrated.env.windows", {}).update(
        {
            "PATH": prefix + ";${env:PATH}",
            "PYTHONUTF8": "1",
            "BROWSER_PATH": paths["browser"],
        }
    )
    write_json(settings_file, settings)
    kernel_file = Path(paths["jupyter_kernel"])
    kernel = json.loads(kernel_file.read_text(encoding="utf-8"))
    kernel_environment = kernel.setdefault("env", {})
    existing_path = kernel_environment.get("PATH", os.environ.get("PATH", ""))
    entries = list(dict.fromkeys(prefixes + existing_path.split(os.pathsep)))
    kernel_environment.update({"PATH": os.pathsep.join(entries), "PYTHONUTF8": "1"})
    write_json(kernel_file, kernel)
    write_json(ROOT / "setup_validation/environment_paths.json", paths)
    utils = ROOT / "utils"
    utils.mkdir(exist_ok=True)
    provenance = []
    for filename in (
        "apply_publication_style.m",
        "audit_publication_figure.m",
        "export_publication_figure.m",
    ):
        source = SKILL / "references/roles/编程手/scripts" / filename
        target = utils / filename
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if (
            target.exists()
            and hashlib.sha256(target.read_bytes()).hexdigest() != digest
        ):
            raise FileExistsError(
                f"Refusing to overwrite a customized helper: {target}"
            )
        if not target.exists():
            shutil.copyfile(source, target)
        provenance.append(
            {
                "source": str(source),
                "project_copy": str(target.relative_to(ROOT)),
                "sha256": digest,
            }
        )
    write_json(utils / "matlab_helper_sources.json", provenance)
    common = '@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\n'
    (ROOT / "Start-MATLAB.cmd").write_bytes(
        (
            common
            + f'"{paths["matlab"]}" -sd "%~dp0." -r "addpath(fullfile(pwd,\'utils\'));"\r\n'
        ).encode("utf-8")
    )
    (ROOT / "Verify-Role-Workflow.cmd").write_bytes(
        (
            common
            + 'set "PYTHONUTF8=1"\r\n"%~dp0.venv\\Scripts\\python.exe" "%~dp0setup_validation\\verify_role_workflow.py"\r\nset "CHECK_EXIT=%ERRORLEVEL%"\r\npause\r\nexit /b %CHECK_EXIT%\r\n'
        ).encode("utf-8")
    )
    report = {
        "software_installed_or_upgraded": False,
        "settings": str(settings_file),
        "kernel": str(kernel_file),
        "path_prefixes": prefixes,
        "matlab_helpers": provenance,
        "launchers": ["Start-MATLAB.cmd", "Verify-Role-Workflow.cmd"],
    }
    write_json(ROOT / "setup_validation/role_configuration.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
