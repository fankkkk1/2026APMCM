"""Archive extra primary documentation and an original CVaR paper for reading."""
import json
from pathlib import Path

from pypdf import PdfReader
from collect_primary_sources import fetch

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ("D03", "optimization", "MOSEK Modeling Cookbook practical optimization", "https://docs.mosek.com/modeling-cookbook/practical.html"),
    ("D04", "validation", "scikit-learn lagged features forecasting example", "https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html"),
    ("D05", "stochastic", "PyPSA stochastic optimization documentation", "https://docs.pypsa.org/latest/user-guide/optimization/stochastic/"),
    ("D06", "risk_measure", "Rockafellar and Uryasev CVaR for general loss distributions author manuscript", "https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf"),
]


def main():
    records = []
    for source in SOURCES:
        if list((ROOT / "sources").glob(source[0] + ".*")):
            raise FileExistsError(source[0])
        record = fetch(source)
        if record.get("status") == "fetched" and record["local_path"].endswith(".pdf"):
            reader = PdfReader(ROOT / record["local_path"])
            pages = [{"pdf_page_1based": i + 1, "text": p.extract_text() or ""} for i, p in enumerate(reader.pages)]
            target = ROOT / "extracted" / (source[0] + ".pages.json")
            target.write_text(json.dumps(pages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            record.update(pdf_pages=len(pages), extracted_path=target.relative_to(ROOT).as_posix())
        records.append(record)
        print(json.dumps({k: record.get(k) for k in ("id", "status", "bytes", "pdf_pages", "error")}, ensure_ascii=False), flush=True)
    (ROOT / "extension_source_manifest.json").write_text(json.dumps({"sources": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
