"""Archive two original papers for selected-page study; never execute sources."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.request

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ("D01", "M31", "No Unbiased Estimator of the Variance of K-Fold Cross-Validation", "https://www.jmlr.org/papers/volume5/grandvalet04a/grandvalet04a.pdf"),
    ("D02", "M30", "On Over-fitting in Model Selection and Subsequent Selection Bias in Performance Evaluation", "https://www.jmlr.org/papers/volume11/cawley10a/cawley10a.pdf"),
]


def main() -> None:
    records = []
    for identifier, previous_id, title, url in SOURCES:
        target = ROOT / "sources" / f"{identifier}.pdf"
        if target.exists():
            raise FileExistsError(target)
        request = urllib.request.Request(url, headers={"User-Agent": "APMCM-study/1.0"})
        with urllib.request.urlopen(request, timeout=35) as response:
            raw = response.read()
            final_url = response.url
        if not raw.startswith(b"%PDF"):
            raise ValueError(f"{identifier} is not PDF")
        target.write_bytes(raw)
        reader = PdfReader(target)
        pages = [{"pdf_page_1based": i + 1, "text": page.extract_text() or ""} for i, page in enumerate(reader.pages)]
        extraction = ROOT / "extracted" / f"{identifier}.pages.json"
        extraction.write_text(json.dumps(pages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        records.append({"id": identifier, "deepens_previous_id": previous_id, "title": title, "requested_url": url,
                        "final_url": final_url, "local_path": target.relative_to(ROOT).as_posix(),
                        "extracted_path": extraction.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(raw).hexdigest(),
                        "bytes": len(raw), "pdf_pages": len(pages), "status": "fetched", "retrieved_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                        "reading_scope_record": "深读与迁移练习.md; selected pages only, not full-paper certification"})
        print(json.dumps(records[-1], ensure_ascii=False), flush=True)
    (ROOT / "deep_reading_manifest.json").write_text(json.dumps({"note": "Supplementary full-PDF retrievals of two existing abstract sources; not two independent new studies", "sources": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
