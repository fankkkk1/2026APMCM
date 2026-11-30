"""Configure launchers and the Jupyter kernel for the installed project runtime."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pypandoc
from jupyter_client.kernelspec import KernelSpecManager

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv/Scripts/python.exe"
assert Path(sys.executable).resolve() == PYTHON.resolve(), "Run with the project .venv interpreter."
DOT = Path.home() / "AppData/Local/Programs/MathModeling/Graphviz-16.1.1/Graphviz-16.1.1-win64/bin/dot.exe"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
PANDOC = Path(pypandoc.get_pandoc_path())
if not PANDOC.is_file() and PANDOC.with_name(PANDOC.name + ".exe").is_file():
    PANDOC = PANDOC.with_name(PANDOC.name + ".exe")
for path in [DOT, EDGE, PANDOC]:
    assert path.is_file(), str(path)

paths = {
    "project": str(ROOT),
    "python": str(PYTHON),
    "python_base": sys.base_prefix,
    "python_version": sys.version.split()[0],
    "graphviz": str(DOT),
    "pandoc": str(PANDOC),
    "browser": str(EDGE),
    "xelatex": "E:/texlive/2023/bin/windows/xelatex.exe",
    "latexmk": "E:/texlive/2023/bin/windows/latexmk.exe",
    "matlab": "E:/Program Files/MATLAB/R2026b/bin/matlab.exe",
    "graphviz_source": "https://gitlab.com/api/v4/projects/4207231/packages/generic/graphviz-releases/16.1.1/windows_10_cmake_Release_Graphviz-16.1.1-win64.zip",
    "graphviz_archive_sha256": "72b1f3a9a1fd3f6e726478c1e044a95483a8fbddec13ba2fb395438d75d001b4",
}
prefix = str(DOT.parent) + ";" + str(PANDOC.parent)
subprocess.run([str(PYTHON), "-m", "ipykernel", "install", "--user", "--name", "2026apmcm", "--display-name", "Python (2026APMCM - Modeling)"], check=True)
kernel_dir = Path(KernelSpecManager().get_kernel_spec("2026apmcm").resource_dir)
kernel_file = kernel_dir / "kernel.json"
kernel = json.loads(kernel_file.read_text(encoding="utf-8"))
kernel.setdefault("env", {}).update({"BROWSER_PATH": str(EDGE), "PYTHONUTF8": "1", "PATH": prefix + ";" + os.environ.get("PATH", "")})
kernel_file.write_text(json.dumps(kernel, ensure_ascii=False, indent=2), encoding="utf-8")
paths["jupyter_kernel"] = str(kernel_file)
(ROOT / "setup_validation/environment_paths.json").write_text(json.dumps(paths, ensure_ascii=False, indent=2), encoding="utf-8")

settings_file = ROOT / ".vscode/settings.json"
settings = json.loads(settings_file.read_text(encoding="utf-8"))
settings["terminal.integrated.env.windows"] = {"BROWSER_PATH": str(EDGE), "PYTHONUTF8": "1", "PATH": prefix + ";${env:PATH}"}
settings_file.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")

common = '@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\n' + f'set "PATH={prefix};%~dp0.venv\\Scripts;%PATH%"\r\n' + f'set "BROWSER_PATH={EDGE}"\r\nset "PYTHONUTF8=1"\r\n'
launchers = {
    "Start-Jupyter.cmd": common + '"%~dp0.venv\\Scripts\\python.exe" -m jupyterlab --ServerApp.ip=127.0.0.1 --notebook-dir=.\r\n',
    "Open-Modeling-Terminal.cmd": common + 'call "%~dp0.venv\\Scripts\\activate.bat"\r\ncmd /k\r\n',
    "Verify-Environment.cmd": common + '"%~dp0.venv\\Scripts\\python.exe" "%~dp0setup_validation\\verify_environment.py"\r\nset "CHECK_EXIT=%ERRORLEVEL%"\r\npause\r\nexit /b %CHECK_EXIT%\r\n',
}
for name, content in launchers.items():
    (ROOT / name).write_bytes(content.encode("utf-8"))
print(json.dumps({"paths_file": str(ROOT / "setup_validation/environment_paths.json"), "kernel": str(kernel_dir), "launchers": list(launchers)}, ensure_ascii=False, indent=2))
