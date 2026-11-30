"""Read-only public-source capture; never installs or executes downloaded code."""
import concurrent.futures
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STAGE = Path(__file__).resolve().parents[1]
SOURCES = [
 ("converter2026.html", "https://www.mdpi.com/2076-3417/16/6/3059"),
 ("nist_potassium.html", "https://physics.nist.gov/PhysRefData/Handbook/Tables/potassiumtable2.htm"),
 ("nist_sodium.html", "https://physics.nist.gov/PhysRefData/Handbook/Tables/sodiumtable2.htm"),
 ("official_2026_rules.pdf", "https://files.apmcm.org/uploads/files/20261020/1792484391858628.pdf"),
]


def get(item):
    name, url = item
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Research source verification"})
        with urllib.request.urlopen(req, timeout=25) as response:
            data = response.read()
            status = response.status
        path = STAGE / "sources" / name
        path.write_bytes(data)
        return dict(url=url, path=str(path), status=status, bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                    downloaded_content_executed=False)
    except Exception as error:
        return dict(url=url, status="RETRIEVAL_FAILED", error=repr(error),
                    downloaded_content_executed=False)


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(get, SOURCES))
    (STAGE / "sources/capture.json").write_text(json.dumps(dict(
        captured_utc=datetime.now(timezone.utc).isoformat(), sources=results),
        ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(results, ensure_ascii=False), flush=True)
