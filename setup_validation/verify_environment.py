"""Exercise the installed modeling environment without downloading or installing software."""

import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "setup_validation"
ARTIFACTS = OUTPUT / "artifacts"
ARTIFACTS.mkdir(exist_ok=True)
PATHS = json.loads((OUTPUT / "environment_paths.json").read_text(encoding="utf-8"))
assert Path(sys.executable).resolve() == Path(PATHS["python"]).resolve(), "Use .venv\\Scripts\\python.exe."
os.environ.update(MPLBACKEND="Agg", PYTHONUTF8="1", BROWSER_PATH=PATHS["browser"])
os.environ["PATH"] = ";".join([str(Path(PATHS["graphviz"]).parent), str(Path(PATHS["pandoc"]).parent), os.environ.get("PATH", "")])
REPORT = {"checked_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(), "python": sys.version, "interpreter": sys.executable,
          "scope": "Synthetic environment smoke tests, not competition research results.", "checks": {}}


def run(command, *, cwd=ROOT, timeout=120):
    result = subprocess.run([str(item) for item in command], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"Exit {result.returncode}: {result.stdout[-2500:]}\n{result.stderr[-2500:]}")
    return result


def save():
    (OUTPUT / "environment_check.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8")


def check(name, function):
    started = time.perf_counter()
    REPORT["running_check"] = name
    save()
    try:
        details = function()
        REPORT["checks"][name] = {"status": "PASS", "seconds": round(time.perf_counter()-started, 2), "details": details}
    except Exception as error:
        REPORT["checks"][name] = {"status": "FAIL", "seconds": round(time.perf_counter()-started, 2), "error": str(error), "traceback": traceback.format_exc()}
    save()
    print(name + ": " + REPORT["checks"][name]["status"], flush=True)


def imports():
    modules = "numpy scipy pandas polars pyarrow sympy networkx simpy h5py hdf5storage netCDF4 pymoo pulp ortools highspy pyomo.environ cvxpy ecos deap optuna SALib skfuzzy pymcdm sklearn statsmodels.api imblearn xgboost lightgbm catboost shap arch pingouin lifelines hmmlearn pmdarima statsforecast tslearn matplotlib.pyplot seaborn plotly kaleido scienceplots PIL imageio skimage cv2 rapidocr_onnxruntime pydot geopandas shapely pyproj pyogrio folium osmnx rasterio openpyxl xlsxwriter xlrd docx pptx pypdf pdfplumber pymupdf reportlab pypandoc tabulate jupyterlab notebook ipykernel ipywidgets ipympl nbconvert nbformat debugpy pytest requests httpx bs4 lxml.etree yaml rich tqdm joblib dill win32com.client xlwings torch torchvision".split()
    errors = {}
    for name in modules:
        try:
            importlib.import_module(name)
        except Exception as error:
            errors[name] = repr(error)
    REPORT["module_imports"] = {"tested": len(modules), "failed": errors}
    assert not errors, errors
    return {"imported_modules": len(modules)}


def optimization():
    import numpy as np
    from scipy.optimize import linprog
    import pulp
    import cvxpy as cp
    from ortools.sat.python import cp_model
    import pyomo.environ as pyo
    result = linprog([-3, -2], A_ub=[[1, 1], [1, 0]], b_ub=[4, 2], bounds=(0, None), method="highs")
    assert result.success and abs(result.fun + 10) < 1e-8
    model = pulp.LpProblem("smoke", pulp.LpMaximize)
    x = model.add_variable("x", lowBound=0, upBound=2)
    y = model.add_variable("y", lowBound=0)
    model += 3*x + 2*y
    model += x+y <= 4
    stats = model.solve(pulp.HiGHS(msg=False))
    assert stats.status_str == "Optimal" and abs(pulp.value(model.objective)-10) < 1e-8
    vector = cp.Variable(2)
    convex = cp.Problem(cp.Minimize(cp.sum_squares(vector-[1, 2])), [vector >= 0])
    convex.solve(solver="CLARABEL")
    np.testing.assert_allclose(vector.value, [1, 2], atol=1e-5)
    integer = cp_model.CpModel()
    ix = integer.new_int_var(0, 2, "x")
    iy = integer.new_int_var(0, 4, "y")
    integer.add(ix+iy <= 4)
    integer.maximize(3*ix+2*iy)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    assert solver.solve(integer) == cp_model.OPTIMAL and solver.objective_value == 10
    algebraic = pyo.ConcreteModel()
    algebraic.x = pyo.Var(bounds=(0, 2))
    algebraic.y = pyo.Var(within=pyo.NonNegativeReals)
    algebraic.objective = pyo.Objective(expr=3*algebraic.x+2*algebraic.y, sense=pyo.maximize)
    algebraic.limit = pyo.Constraint(expr=algebraic.x+algebraic.y <= 4)
    pyo.SolverFactory("appsi_highs").solve(algebraic)
    assert abs(pyo.value(algebraic.objective)-10) < 1e-8
    return {"scipy_lp": -result.fun, "pulp_highs": 10, "ortools_integer": 10, "pyomo_highs": 10, "cvxpy_solvers": cp.installed_solvers()}


def sensitivity_and_decisions():
    import numpy as np
    from SALib.sample import sobol as sampling
    from SALib.analyze import sobol as analysis
    from pymcdm.methods import TOPSIS
    problem = {"num_vars": 2, "names": ["a", "b"], "bounds": [[0, 1], [0, 1]]}
    samples = sampling.sample(problem, 256, calc_second_order=False, seed=2026)
    indices = analysis.analyze(problem, samples[:, 0]+2*samples[:, 1], calc_second_order=False, seed=2026, print_to_console=False)
    np.testing.assert_allclose(indices["S1"], [0.2, 0.8], atol=0.08)
    scores = TOPSIS()(np.array([[1., 5.], [2., 3.], [4., 1.]]), np.array([0.5, 0.5]), np.array([1, -1]))
    assert int(np.argmax(scores)) == 2
    return {"sobol_S1": indices["S1"].tolist(), "topsis_best_row_1based": 3}


def statistics_and_boosting():
    import numpy as np
    from statsmodels.tsa.arima.model import ARIMA
    from xgboost import XGBRegressor
    from lightgbm import LGBMRegressor
    from catboost import CatBoostRegressor
    rng = np.random.default_rng(2026)
    series = np.zeros(100)
    for index in range(1, len(series)):
        series[index] = 0.5*series[index-1] + rng.normal()
    model = ARIMA(series, order=(1, 0, 0)).fit()
    assert model.mle_retvals["converged"] and np.all(np.isfinite(model.forecast(5)))
    features = rng.normal(size=(40, 2))
    target = features[:, 0]*2-features[:, 1]
    estimators = [XGBRegressor(n_estimators=3, max_depth=2, n_jobs=1, verbosity=0),
                  LGBMRegressor(n_estimators=3, max_depth=2, n_jobs=1, verbosity=-1),
                  CatBoostRegressor(iterations=3, depth=2, verbose=False, thread_count=1, allow_writing_files=False)]
    for estimator in estimators:
        estimator.fit(features, target)
        assert np.all(np.isfinite(estimator.predict(features[:3])))
    return {"arima_forecast_length": 5, "boosters": [type(item).__name__ for item in estimators], "seed": 2026}


def tables_and_scientific_files():
    import numpy as np
    import pandas as pd
    import polars as pl
    import h5py
    import hdf5storage
    import netCDF4
    frame = pd.DataFrame({"id": [1, 2, 3], "value": [2., 4., 6.]})
    frame.to_excel(ARTIFACTS / "table.xlsx", index=False)
    pd.testing.assert_frame_equal(pd.read_excel(ARTIFACTS / "table.xlsx").astype(frame.dtypes), frame)
    frame.to_parquet(ARTIFACTS / "table.parquet", index=False)
    assert pl.read_parquet(ARTIFACTS / "table.parquet").shape == (3, 2)
    matrix = np.arange(6).reshape(2, 3)
    with h5py.File(ARTIFACTS / "matrix.h5", "w") as file:
        file["matrix"] = matrix
    with h5py.File(ARTIFACTS / "matrix.h5") as file:
        np.testing.assert_array_equal(file["matrix"][:], matrix)
    hdf5storage.savemat(str(ARTIFACTS / "matrix.mat"), {"matrix": matrix}, format="7.3", store_python_metadata=False)
    np.testing.assert_array_equal(hdf5storage.loadmat(str(ARTIFACTS / "matrix.mat"))["matrix"], matrix)
    with netCDF4.Dataset(ARTIFACTS / "grid.nc", "w") as file:
        file.createDimension("n", 3)
        file.createVariable("values", "f8", ("n",))[:] = [1, 2, 3]
    with netCDF4.Dataset(ARTIFACTS / "grid.nc") as file:
        np.testing.assert_allclose(file["values"][:], [1, 2, 3])
    return {"formats": ["XLSX", "Parquet", "HDF5", "MATLAB v7.3", "NetCDF"]}


def geographic_files():
    import numpy as np
    import geopandas as gpd
    from shapely.geometry import Point
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    frame = gpd.GeoDataFrame({"id": [1]}, geometry=[Point(116.4, 39.9)], crs="EPSG:4326")
    projected = frame.to_crs("EPSG:3857")
    assert np.isfinite(projected.geometry.x.iloc[0])
    frame.to_file(ARTIFACTS / "point.gpkg", driver="GPKG", engine="pyogrio")
    assert len(gpd.read_file(ARTIFACTS / "point.gpkg", engine="pyogrio")) == 1
    data = np.arange(16, dtype="uint16").reshape(4, 4)
    with MemoryFile() as memory:
        with memory.open(driver="GTiff", height=4, width=4, count=1, dtype="uint16", crs="EPSG:4326", transform=from_origin(100, 40, 0.1, 0.1)) as file:
            file.write(data, 1)
        with memory.open() as file:
            np.testing.assert_array_equal(file.read(1), data)
    return {"vector": "GeoPackage round trip", "raster": "GeoTIFF in memory", "projection": "EPSG:4326 to EPSG:3857"}


def torch_cpu():
    import torch
    from torchvision.ops import nms
    torch.set_num_threads(1)
    vector = torch.tensor([1., 2.], requires_grad=True)
    (vector**2).sum().backward()
    assert torch.equal(vector.grad, torch.tensor([2., 4.]))
    kept = nms(torch.tensor([[0., 0., 1., 1.], [0., 0., 1., 1.]]), torch.tensor([0.9, 0.8]), 0.5)
    assert kept.tolist() == [0]
    return {"version": torch.__version__, "device": "cpu", "autograd": True, "torchvision_native_nms": True}


def ocr():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from rapidocr_onnxruntime import RapidOCR
    canvas = Image.new("RGB", (850, 140), "white")
    ImageDraw.Draw(canvas).text((30, 25), "数学建模 2026", font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 60), fill="black")
    canvas.save(ARTIFACTS / "ocr_input.png")
    results, _ = RapidOCR()(np.asarray(canvas))
    text = " ".join(item[1] for item in (results or []))
    assert "2026" in text and "数学" in text, text
    return {"recognized_text": text, "source": "Synthetic locally rendered Chinese text; local CPU OCR."}


def plotly_export():
    import plotly.graph_objects as go
    figure = go.Figure(go.Scatter(x=[0, 1, 2], y=[0, 1, 4], mode="lines+markers"))
    figure.update_layout(template="plotly_white", title="Static export check", xaxis_title="x", yaxis_title="x squared")
    destination = ARTIFACTS / "plotly_export.png"
    figure.write_image(destination, width=700, height=450, scale=1)
    assert destination.stat().st_size > 1000
    return {"image": str(destination), "browser": PATHS["browser"]}


def graphviz():
    source = ARTIFACTS / "workflow.dot"
    source.write_text('digraph check { rankdir=LR; node [shape=box,fontname="Microsoft YaHei"]; a [label="输入"]; b [label="模型"]; c [label="验证"]; a->b->c; }', encoding="utf-8")
    run([PATHS["graphviz"], "-Tpng", source, "-o", ARTIFACTS / "workflow.png"])
    version = run([PATHS["graphviz"], "-V"])
    return {"version": (version.stdout+version.stderr).strip(), "chinese_diagram": str(ARTIFACTS / "workflow.png")}


def document_pipeline():
    import pypandoc
    from docx import Document
    import pymupdf
    from pypdf import PdfReader
    document = ARTIFACTS / "pandoc_check.docx"
    pypandoc.convert_text("# Environment check\n\nSynthetic formula:\n\n$$x^2+y^2=1$$\n", to="docx", format="markdown", outputfile=str(document))
    loaded = Document(document)
    assert loaded.paragraphs[0].text == "Environment check"
    assert loaded.part._element.xpath(".//m:oMath")
    tex = ARTIFACTS / "latex_check.tex"
    tex.write_text(r"""\documentclass[UTF8,a4paper]{ctexart}
\usepackage{amsmath,booktabs}
\begin{document}
\section*{数学建模环境验证}
此页为安装验证使用的合成示例，不含比赛数据或结论。
\[
\begin{pmatrix}3&1\\1&2\end{pmatrix}
\begin{pmatrix}2\\3\end{pmatrix}
=\begin{pmatrix}9\\8\end{pmatrix}.
\]
\begin{center}\begin{tabular}{lc}\toprule
检查项目 & 状态\\\midrule
中文排版 & 通过\\数学公式 & 通过\\\bottomrule
\end{tabular}\end{center}
\end{document}
""", encoding="utf-8")
    result = run([PATHS["xelatex"], "-halt-on-error", "-interaction=nonstopmode", "-output-directory="+str(ARTIFACTS), tex], timeout=120)
    assert "Missing character:" not in result.stdout
    pdf = tex.with_suffix(".pdf")
    assert len(PdfReader(pdf).pages) == 1
    with pymupdf.open(pdf) as file:
        assert "数学建模" in file[0].get_text().replace(" ", "")
        file[0].get_pixmap(matrix=pymupdf.Matrix(1, 1)).save(ARTIFACTS / "latex_check.png")
    return {"pandoc_version": str(pypandoc.get_pandoc_version()), "docx_native_equations": True, "xelatex_pdf_pages": 1, "pdf_preview": str(ARTIFACTS / "latex_check.png")}


def notebook():
    import nbformat
    from nbclient import NotebookClient
    destination = ROOT / "output/jupyter-notebook/environment-check.ipynb"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        helper = Path.home() / ".codex/skills/jupyter-notebook/scripts/new_notebook.py"
        run([sys.executable, helper, "--kind", "tutorial", "--title", "数学建模环境快速验证", "--out", destination])
    book = nbformat.read(destination, as_version=4)
    book.cells = [
        nbformat.v4.new_markdown_cell("# 数学建模环境快速验证\n面向初次使用本项目的队员。需要了解 Python 基本语法。运行后可验证符号计算、线性规划和中文绘图。以下全部为合成示例。\n\n顺序：检查解释器 → 求解方程 → 线性规划 → 绘图与练习。"),
        nbformat.v4.new_code_cell("%matplotlib inline\nimport sys\nimport numpy as np\nimport matplotlib.pyplot as plt\nimport sympy as sp\nprint(sys.executable)\nprint('NumPy:', np.__version__)"),
        nbformat.v4.new_markdown_cell("## 1. 符号计算\n方程的两个实根应为 2 和 3。"),
        nbformat.v4.new_code_cell("x = sp.symbols('x', real=True)\nroots = sp.solveset(x**2 - 5*x + 6, x, domain=sp.S.Reals)\nassert roots == sp.FiniteSet(2, 3)\nroots"),
        nbformat.v4.new_markdown_cell("## 2. 线性规划\n最大化 3x+2y，满足 x+y≤4、0≤x≤2、y≥0。最优目标值应为 10。"),
        nbformat.v4.new_code_cell("from scipy.optimize import linprog\nresult = linprog([-3, -2], A_ub=[[1, 1], [1, 0]], b_ub=[4, 2], bounds=(0, None), method='highs')\nassert result.success and abs(result.fun + 10) < 1e-8\nprint('解:', result.x, '目标值:', -result.fun)"),
        nbformat.v4.new_markdown_cell("## 3. 中文绘图与练习\n将下方曲线改为 y=x³ 并重新运行，观察负半轴上的变化。解题框架已给出；把 `power=2` 改成 `power=3` 即可。\n\n常见问题：若导入库失败，先确认内核为 **Python (2026APMCM - Modeling)**。扩展练习：给曲线增加单位、图例和网格。"),
        nbformat.v4.new_code_cell("power = 2\ngrid = np.linspace(-2, 2, 100)\nfig, ax = plt.subplots(figsize=(6, 3.5), layout='constrained')\nax.plot(grid, grid**power, color='#0072B2', label=f'y=x^{power}')\nax.set(xlabel='x', ylabel='y', title='中文绘图验证（合成函数）')\nax.legend()\nplt.show()"),
    ]
    book.metadata.kernelspec = {"name": "2026apmcm", "display_name": "Python (2026APMCM - Modeling)", "language": "python"}
    executed = NotebookClient(book, timeout=120, kernel_name="2026apmcm", resources={"metadata": {"path": str(ROOT)}}).execute()
    nbformat.write(executed, destination)
    return {"notebook": str(destination), "executed_code_cells": sum(cell.cell_type == "code" for cell in executed.cells)}


def developer_tools():
    pip_result = run([sys.executable, "-m", "pip", "check"])
    ruff = run([sys.executable, "-m", "ruff", "--version"])
    vscode = run(["E:/Microsoft VS Code/bin/code.cmd", "--list-extensions"])
    required = ["ms-python.python", "ms-toolsai.jupyter", "charliermarsh.ruff", "james-yu.latex-workshop"]
    assert all(name in vscode.stdout.splitlines() for name in required)
    return {"pip_check": pip_result.stdout.strip(), "ruff": ruff.stdout.strip(), "vscode_extensions": required}


def freeze():
    frozen = run([sys.executable, "-m", "pip", "freeze", "--all"]).stdout
    lock = "# Verified Windows x64 / Python 3.12 environment.\n--extra-index-url https://download.pytorch.org/whl/cpu\n"+frozen
    (ROOT / "requirements-modeling.lock.txt").write_text(lock, encoding="utf-8")
    versions = {distribution.metadata["Name"]: distribution.version for distribution in importlib.metadata.distributions() if distribution.metadata["Name"]}
    REPORT["package_versions"] = dict(sorted(versions.items(), key=lambda pair: pair[0].lower()))
    if (OUTPUT / "matlab_check.json").exists():
        REPORT["matlab_initial_probe"] = json.loads((OUTPUT / "matlab_check.json").read_text(encoding="utf-8"))
    return {"locked_packages": len(versions), "lock_file": str(ROOT / "requirements-modeling.lock.txt")}


CHECKS = [("module_imports", imports), ("optimization_solvers", optimization), ("sensitivity_and_decisions", sensitivity_and_decisions),
          ("statistics_and_boosting", statistics_and_boosting), ("tables_and_scientific_files", tables_and_scientific_files),
          ("geographic_files", geographic_files), ("pytorch_cpu", torch_cpu), ("chinese_ocr", ocr),
          ("plotly_static_export", plotly_export), ("graphviz", graphviz), ("document_pipeline", document_pipeline),
          ("executed_notebook", notebook), ("developer_tools", developer_tools), ("version_lock", freeze)]


def main():
    import argparse
    global REPORT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", action="append", choices=[name for name, _ in CHECKS], help="Rerun a selected check while retaining results from the same package environment.")
    selected = parser.parse_args().only
    if selected:
        previous = json.loads((OUTPUT / "environment_check.json").read_text(encoding="utf-8"))
        installed = {distribution.metadata["Name"]: distribution.version for distribution in importlib.metadata.distributions() if distribution.metadata["Name"]}
        assert installed == previous.get("package_versions"), "Packages changed; run the full validation."
        assert previous["python"] == sys.version, "Interpreter changed; run the full validation."
        REPORT = previous
    REPORT["last_run_scope"] = selected or "all"
    REPORT["last_run_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    for name, function in CHECKS:
        if not selected or name in selected:
            check(name, function)
    REPORT.pop("running_check", None)
    REPORT["failed_checks"] = [name for name, result in REPORT["checks"].items() if result["status"] != "PASS"]
    REPORT["status"] = "PASS" if not REPORT["failed_checks"] else "FAIL"
    save()
    print(json.dumps({"status": REPORT["status"], "checks": len(REPORT["checks"]), "failed": REPORT["failed_checks"], "report": str(OUTPUT / "environment_check.json")}, ensure_ascii=False, indent=2))
    return 0 if REPORT["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
