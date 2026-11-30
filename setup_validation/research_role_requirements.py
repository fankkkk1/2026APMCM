"""Read official GitHub repositories and installed metadata; never install anything."""

from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "setup_validation/role_research"
PROJECTS = [
    ("模型与符号", "numpy", "numpy/numpy"),
    ("模型与数值", "scipy", "scipy/scipy"),
    ("模型与符号", "sympy", "sympy/sympy"),
    ("数据处理", "pandas", "pandas-dev/pandas"),
    ("图论模型", "networkx", "networkx/networkx"),
    ("统计预测", "statsmodels", "statsmodels/statsmodels"),
    ("机器学习", "scikit-learn", "scikit-learn/scikit-learn"),
    ("凸优化", "cvxpy", "cvxpy/cvxpy"),
    ("线性整数规划", "pulp", "coin-or/pulp"),
    ("组合优化", "ortools", "google/or-tools"),
    ("开源求解器", "highspy", "ERGO-Code/HiGHS"),
    ("多目标优化", "pymoo", "anyoptimization/pymoo"),
    ("灵敏度分析", "SALib", "SALib/SALib"),
    ("深度学习（可选）", "torch", "pytorch/pytorch"),
    ("交互实验", "jupyterlab", "jupyterlab/jupyterlab"),
    ("Word处理", "python-docx", "python-openxml/python-docx"),
    ("Excel处理", "XlsxWriter", "jmcnamara/XlsxWriter"),
    ("PDF处理", "pypdf", "py-pdf/pypdf"),
    ("PDF渲染", "PyMuPDF", "pymupdf/PyMuPDF"),
    ("论文转换", "pypandoc_binary", "jgm/pandoc"),
    (
        "MATLAB-Python 接口（可选）",
        "matlabengine",
        "mathworks/matlab-engine-for-python",
    ),
    ("学术数据源", None, "ourresearch/openalex-docs"),
    ("角色工作流", None, "XiaoMaColtAI/math-modeling-skill"),
]
QUERIES = [
    "mathematical modeling python",
    "convex optimization in:name,description language:Python",
    "docx pandoc in:readme language:Python",
    "mathematical modeling user:MathWorks-Teaching-Resources",
]


def fetch(url, *, params=None):
    response = requests.get(
        url,
        params=params,
        timeout=35,
        headers={
            "User-Agent": "APMCM-role-environment-audit",
            "Accept": "application/vnd.github+json",
        },
    )
    response.raise_for_status()
    return response


def inspect(item):
    role, package, repo = item
    target = OUT / repo.replace("/", "__")
    target.mkdir(parents=True, exist_ok=True)
    record = {
        "purpose": role,
        "package": package,
        "repository": repo,
        "url": f"https://github.com/{repo}",
    }
    if package:
        try:
            distribution = md.distribution(package)
            record["installed_version"] = distribution.version
            record["installed_requires_python"] = distribution.metadata.get(
                "Requires-Python"
            )
            record["installed_requirements"] = distribution.requires or []
        except md.PackageNotFoundError:
            record["installed_version"] = None
    try:
        meta = fetch(f"https://api.github.com/repos/{repo}").json()
        (target / "repository.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        record.update(
            default_branch=meta["default_branch"],
            archived=meta["archived"],
            canonical_repository=meta["full_name"],
            description=meta["description"],
        )
        snapshots = []
        for filename in ("pyproject.toml", "README.md", "README.rst"):
            url = f"https://raw.githubusercontent.com/{repo}/{meta['default_branch']}/{filename}"
            try:
                response = fetch(url)
            except requests.HTTPError as error:
                if error.response.status_code == 404:
                    continue
                raise
            (target / filename).write_bytes(response.content)
            snapshot = {
                "url": url,
                "file": str((target / filename).relative_to(ROOT)),
                "sha256": hashlib.sha256(response.content).hexdigest(),
            }
            snapshots.append(snapshot)
            if filename == "pyproject.toml":
                project = tomllib.loads(response.text).get("project", {})
                record["upstream_development_requires_python"] = project.get(
                    "requires-python"
                )
                record["upstream_development_dependencies"] = project.get(
                    "dependencies", []
                )
            elif filename.startswith("README"):
                break
        record.update(status="VERIFIED", snapshots=snapshots)
    except (requests.RequestException, ValueError, KeyError, OSError) as error:
        record.update(status="UNVERIFIED", error=f"{type(error).__name__}: {error}")
    return record


def main():
    assert (
        Path(sys.executable).resolve() == (ROOT / ".venv/Scripts/python.exe").resolve()
    )
    OUT.mkdir(parents=True, exist_ok=True)
    searches = []
    for query in QUERIES:
        entry = {"query": query}
        try:
            result = fetch(
                "https://api.github.com/search/repositories",
                params={"q": query, "per_page": 5},
            ).json()
            entry.update(
                status="VERIFIED",
                total_count=result.get("total_count"),
                items=[
                    {
                        "repository": x["full_name"],
                        "url": x["html_url"],
                        "description": x["description"],
                    }
                    for x in result.get("items", [])
                ],
            )
        except (requests.RequestException, ValueError, KeyError) as error:
            entry.update(status="UNVERIFIED", error=str(error))
        searches.append(entry)
    with ThreadPoolExecutor(max_workers=5) as pool:
        records = list(pool.map(inspect, PROJECTS))
    report = {
        "checked_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "method": "GitHub repository search, official repository metadata and README/pyproject snapshots; no installation or source execution",
        "version_policy": "Installed release metadata and runtime tests decide compatibility. Development-branch requirements do not justify upgrading the verified environment.",
        "searches": searches,
        "projects": records,
    }
    (OUT / "github_requirements.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "searched": len(searches),
                "verified_searches": sum(x["status"] == "VERIFIED" for x in searches),
                "repositories": len(records),
                "verified": sum(x["status"] == "VERIFIED" for x in records),
                "unverified": [
                    {"repo": x["repository"], "error": x.get("error")}
                    for x in records
                    if x["status"] != "VERIFIED"
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
