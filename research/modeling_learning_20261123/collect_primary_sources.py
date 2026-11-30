"""Archive public primary-source reading material; never execute downloaded content."""
from __future__ import annotations

import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.request

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ("R01", "rules", "2026 APMCM official homepage", "https://apmcm.org/"),
    ("M01", "modeling", "SIAM GAIMME second edition", "https://www.siam.org/media/hcfdanrb/gaimme-full_color_for_online_viewing.pdf"),
    ("M02", "modeling", "NIST simulation verification validation and uncertainty", "https://www.nist.gov/publications/summary-industrial-verification-validation-and-uncertainty-quantification-procedures"),
    ("M03", "validation", "scikit-learn common pitfalls", "https://scikit-learn.org/stable/common_pitfalls.html"),
    ("M04", "validation", "scikit-learn cross validation", "https://scikit-learn.org/stable/modules/cross_validation.html"),
    ("M05", "validation", "Nested versus non-nested CV", "https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html"),
    ("M06", "validation", "scikit-learn dummy baselines", "https://scikit-learn.org/stable/modules/model_evaluation.html#dummy-estimators"),
    ("M07", "optimization", "SciPy least_squares", "https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html"),
    ("M08", "optimization", "SciPy curve_fit", "https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.curve_fit.html"),
    ("M09", "optimization", "SciPy linprog", "https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linprog.html"),
    ("M10", "optimization", "SciPy milp", "https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html"),
    ("M11", "dynamics", "SciPy solve_ivp", "https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html"),
    ("M12", "uncertainty", "SciPy bootstrap", "https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html"),
    ("M13", "sensitivity", "SALib basics", "https://salib.readthedocs.io/en/latest/user_guide/basics.html"),
    ("M14", "sensitivity", "SALib Sobol sampling and analysis API", "https://salib.readthedocs.io/en/latest/api/SALib.analyze.html#module-SALib.analyze.sobol"),
    ("M15", "numerical", "NumPy condition number", "https://numpy.org/doc/stable/reference/generated/numpy.linalg.cond.html"),
    ("M16", "numerical", "NumPy linear least squares", "https://numpy.org/doc/stable/reference/generated/numpy.linalg.lstsq.html"),
    ("M17", "optimization", "MATLAB optimization stopping criteria", "https://www.mathworks.com/help/optim/ug/tolerances-and-stopping-criteria.html"),
    ("M18", "optimization", "MATLAB intlinprog", "https://www.mathworks.com/help/optim/ug/intlinprog.html"),
    ("M19", "optimization", "MATLAB fmincon", "https://www.mathworks.com/help/optim/ug/fmincon.html"),
    ("M20", "numerical", "MATLAB avoid matrix inverses", "https://www.mathworks.com/help/matlab/ref/inv.html"),
    ("C01", "reproducibility", "NumPy random stream compatibility policy", "https://numpy.org/doc/stable/reference/random/compatibility.html"),
    ("C02", "reproducibility", "NumPy parallel random generation", "https://numpy.org/doc/stable/reference/random/parallel.html"),
    ("C03", "testing", "NumPy allclose", "https://numpy.org/doc/stable/reference/generated/numpy.allclose.html"),
    ("C04", "testing", "pytest approximation reference", "https://docs.pytest.org/en/stable/reference/reference.html#pytest-approx"),
    ("C05", "performance", "MATLAB preallocation", "https://www.mathworks.com/help/matlab/matlab_prog/preallocating-arrays.html"),
    ("C06", "performance", "MATLAB profiler", "https://www.mathworks.com/help/matlab/matlab_prog/profiling-for-improving-performance.html"),
    ("C07", "reproducibility", "MATLAB rng", "https://www.mathworks.com/help/matlab/ref/rng.html"),
    ("C08", "data", "pandas merge validation", "https://pandas.pydata.org/docs/reference/api/pandas.merge.html"),
    ("C09", "data", "pandas missing data", "https://pandas.pydata.org/docs/user_guide/missing_data.html"),
    ("C10", "performance", "SciPy sparse matrices", "https://docs.scipy.org/doc/scipy/tutorial/sparse.html"),
    ("W01", "writing", "Ten simple rules for structuring papers", "https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005619"),
    ("W02", "workflow", "Good enough practices in scientific computing", "https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005510"),
    ("W03", "workflow", "Ten simple rules for quick and dirty scientific programming", "https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008549"),
]


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def fetch(source: tuple[str, str, str, str]) -> dict:
    identifier, topic, title, url = source
    record = dict(id=identifier, topic=topic, title=title, requested_url=url, started_at=now())
    try:
        request = urllib.request.Request(url.split("#")[0], headers={"User-Agent": "APMCM-study/1.0 (public-document reading)"})
        with urllib.request.urlopen(request, timeout=35) as response:
            raw = response.read()
            record.update(final_url=response.url, content_type=response.headers.get("Content-Type", ""), http_status=response.status)
        is_pdf = raw.startswith(b"%PDF")
        extension = ".pdf" if is_pdf else ".html"
        file = ROOT / "sources" / (identifier + extension)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)
        record.update(local_path=file.relative_to(ROOT).as_posix(), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        if not is_pdf:
            soup = BeautifulSoup(raw, "html.parser")
            main = soup.find("main") or soup.find("article") or soup.body or soup
            for element in main.find_all(["script", "style", "nav", "header", "footer"]):
                element.decompose()
            text = main.get_text("\n", strip=True)
            text_file = ROOT / "extracted" / (identifier + ".txt")
            text_file.parent.mkdir(parents=True, exist_ok=True)
            text_file.write_text(text + "\n", encoding="utf-8")
            record.update(extracted_path=text_file.relative_to(ROOT).as_posix(), text_characters=len(text))
        record.update(status="fetched", finished_at=now(), reading_status="not_yet_reviewed")
    except Exception as error:
        record.update(status="failed", error=str(error), finished_at=now())
    return record


def main() -> None:
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(fetch, SOURCES))
    target = ROOT / "source_manifest.json"
    target.write_text(json.dumps({"retrieval_date": "2026-11-23", "sources": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for result in results:
        print(json.dumps({key: result.get(key) for key in ("id", "status", "bytes", "text_characters", "error")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
