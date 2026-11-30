"""Read-only primary-source archive for extended topics; no upstream execution."""
import json
from pathlib import Path
from collect_primary_sources import fetch

ROOT=Path(__file__).resolve().parent
SOURCES=[
    ("E01","multiobjective","pymoo performance indicators","https://pymoo.org/misc/indicators.html"),
    ("E02","multiobjective","pymoo problem formulation","https://pymoo.org/getting_started/part_2.html"),
    ("E03","multiobjective","pymoo convergence and evaluation","https://pymoo.org/getting_started/part_4.html"),
    ("E04","performance","Python timeit documentation","https://docs.python.org/3.12/library/timeit.html"),
    ("E05","performance","Python deterministic profilers","https://docs.python.org/3.12/library/profile.html"),
    ("E06","interchange","SciPy loadmat API","https://docs.scipy.org/doc/scipy/reference/generated/scipy.io.matlab.loadmat.html"),
    ("E07","interchange","SciPy savemat API","https://docs.scipy.org/doc/scipy/reference/generated/scipy.io.matlab.savemat.html"),
    ("E08","review_method","Scientific Agent Skills current arXiv record","https://arxiv.org/abs/2609.00065"),
]


def main():
    records=[]
    for source in SOURCES:
        if list((ROOT/"sources").glob(source[0]+".*")):
            raise FileExistsError(source[0])
        result=fetch(source)
        records.append(result)
        print(json.dumps({k:result.get(k) for k in ["id","status","bytes","error"]},ensure_ascii=False),flush=True)
    (ROOT/"topic_source_manifest.json").write_text(json.dumps({"sources":records},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
