"""Check the six authorized Codex skills using existing Python packages only."""

import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import traceback


OUTPUT = Path(__file__).resolve().parent
SKILLS = Path.home() / ".codex" / "skills"
EXPECTED = {
    "math-modeling": "252b8d70f6080c78e358b0904d2ce739636a6d233e220640ff51a3defd253a7c",
    "sympy": "74540d16a2c4e920a62685635822aeaa9eb0df4b6ecee8e96df9f65e590d8b8e",
    "pymoo": "1cd37c2eaf4fa1806d9c80c235982ae0b8669b731c2d57cc144cb5cbc0b1bba7",
    "scikit-learn": "fe68d54967aab64ee46533bd4efa749e748f6787b4096a2400e0968a52aaf562",
    "statsmodels": "fd9390102751eca3fed438ed9901834655df7380aa719ca027ec61dc9d09bcd3",
    "scientific-visualization": "bddc46cb5e027db1a0ddf7e9674cefe4f54bb259f78e77cf2960fe0368f0e5ae",
}
report = {
    "scope": "Installation and basic API smoke checks; no contest workflow executed.",
    "package_policy": "This verification script does not install or upgrade packages.",
    "python": sys.version.split()[0],
    "interpreter": sys.executable,
    "sources": [
        {"repo": "XiaoMaColtAI/math-modeling-skill", "commit": "061c60d17d6326807f24373feaef3e7c9b8af4a9"},
        {"repo": "K-Dense-AI/scientific-agent-skills", "commit": "2d2065fb4520fa3f3f2bcf61cff26ec8b7eba4b5"},
    ],
    "skills": [],
    "checks": {},
}
for name, expected in EXPECTED.items():
    entry = SKILLS / name / "SKILL.md"
    digest = hashlib.sha256(entry.read_bytes()).hexdigest()
    assert digest == expected, f"Entry hash mismatch: {name}"
    assert f"name: {name}" in entry.read_text(encoding="utf-8")
    report["skills"].append({"name": name, "path": str(entry.parent), "sha256": digest, "status": "PASS"})

for relative in [
    "使用指南.md", "references/roles/建模手/SKILL.md",
    "references/roles/编程手/SKILL.md", "references/roles/论文手/SKILL.md",
    "references/算法索引.md", "tools/figure/SKILL.md", "tools/docx/SKILL.md",
]:
    assert (SKILLS / "math-modeling" / relative).is_file(), relative
report["checks"]["main_support_files"] = {"status": "PASS", "checked": 7}

report["versions"] = {}
for package in ["sympy", "scikit-learn", "statsmodels", "numpy", "scipy", "matplotlib", "pandas"]:
    try:
        report["versions"][package] = importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        report["versions"][package] = None

def run_check(name, function):
    try:
        report["checks"][name] = {"status": "PASS", **function()}
    except Exception as error:
        report["checks"][name] = {"status": "ENVIRONMENT_ERROR", "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc()}

def check_sympy():
    import sympy as sp
    x = sp.symbols("x", real=True)
    equation = x**2 - 5*x + 6
    roots = sp.solveset(equation, x, domain=sp.S.Reals)
    assert roots == sp.FiniteSet(2, 3)
    assert all(sp.simplify(equation.subs(x, root)) == 0 for root in roots)
    return {"equation": str(equation), "roots": sorted(map(int, roots))}

def check_sklearn():
    import numpy as np
    from sklearn.linear_model import LinearRegression
    from sklearn.metrics import mean_squared_error
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    features = np.linspace(-3, 3, 60).reshape(-1, 1)
    target = 3*features[:, 0] + 2
    x_train, x_test, y_train, y_test = train_test_split(features, target, test_size=0.25, random_state=2026)
    pipeline = make_pipeline(StandardScaler(), LinearRegression()).fit(x_train, y_train)
    rmse = float(np.sqrt(mean_squared_error(y_test, pipeline.predict(x_test))))
    assert rmse < 1e-10
    return {"data": "synthetic y=3x+2", "test_rmse": rmse, "seed": 2026}

def check_statsmodels():
    import numpy as np
    import statsmodels.api as sm
    features = np.linspace(-3, 3, 60).reshape(-1, 1)
    target = 3*features[:, 0] + 2
    ols = sm.OLS(target, sm.add_constant(features, has_constant="add"), missing="raise").fit()
    assert np.allclose(ols.params, [2, 3], atol=1e-10)
    return {"intercept": float(ols.params[0]), "slope": float(ols.params[1])}

def check_figure():
    demo_base = OUTPUT / "figure_export_demo"
    command = [sys.executable, "-X", "utf8", str(SKILLS / "scientific-visualization/scripts/figure_export.py"),
               "--demo", str(demo_base), "--formats", "png,svg", "--manifest", "--force"]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    report["checks"]["figure_command"] = {"command": command, "exit_code": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
    assert result.returncode == 0, result.stderr
    for extension in ["png", "svg"]:
        file = demo_base.with_suffix("." + extension)
        assert file.is_file() and file.stat().st_size > 0
    return {"figure": str(demo_base.with_suffix(".png")), "data": "analytical sin/cos; bundled export demo"}

run_check("sympy", check_sympy)
run_check("scikit-learn", check_sklearn)
run_check("statsmodels", check_statsmodels)
run_check("scientific-visualization", check_figure)

def check_pymoo():
    import numpy as np
    from pymoo.algorithms.moo.nsga2 import NSGA2
    from pymoo.optimize import minimize
    from pymoo.problems import get_problem
    problem = get_problem("zdt1", n_var=5)
    result = minimize(problem, NSGA2(pop_size=20), ("n_gen", 8), seed=2026)
    assert result.X is not None and result.F is not None
    assert result.F.shape[1] == 2 and np.all(np.isfinite(result.F))
    np.testing.assert_allclose(problem.evaluate(result.X), result.F)
    assert np.all(result.CV <= 1e-8)
    return {"skill_installed": True, "package_installed": True, "returned_points": len(result.F), "evaluations": result.algorithm.evaluator.n_eval, "scope": "Bounded API smoke test; no convergence claim."}

run_check("pymoo", check_pymoo)
report["limitations"] = ["Basic API checks do not verify every skill feature or a complete competition solution.", "Installed package versions are recorded; some differ from the upstream skill's reviewed versions."]
report["installation_status"] = "PASS"
report["runtime_status"] = "BLOCKED" if any(check.get("status") in ["ENVIRONMENT_ERROR", "DEPENDENCY_MISSING"] for check in report["checks"].values()) else "PASS"
destination = OUTPUT / "installation_check.json"
destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"report": str(destination), "skills_installed": len(report["skills"]), "versions": report["versions"], "checks": {name: check.get("status", check.get("exit_code")) for name, check in report["checks"].items()}}, ensure_ascii=False, indent=2))
