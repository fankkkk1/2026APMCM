"""Capture primary method documentation and a model-selection paper read-only."""
import concurrent.futures
import hashlib
import json
import urllib.request
from datetime import datetime,timezone
from pathlib import Path

STAGE=Path(__file__).resolve().parents[1]
SOURCES=[
 ("scipy_svd.html","https://docs.scipy.org/doc/scipy/reference/generated/scipy.linalg.svd.html"),
 ("sklearn_pitfalls.html","https://scikit-learn.org/stable/common_pitfalls.html"),
 ("sklearn_nested_cv.html","https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html"),
 ("cawley_talbot_2010.html","https://jmlr.org/papers/v11/cawley10a.html"),
]


def fetch(item):
    name,url=item
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Scientific method source verification"})
        with urllib.request.urlopen(req,timeout=25) as reply:
            data=reply.read();status=reply.status
        p=STAGE/"sources"/name
        if p.exists():raise FileExistsError(p)
        p.write_bytes(data)
        return dict(url=url,status=status,path=str(p.relative_to(STAGE)),bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),downloaded_content_executed=False)
    except Exception as exc:
        return dict(url=url,status="RETRIEVAL_FAILED",error=repr(exc),downloaded_content_executed=False)


if __name__=="__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        sources=list(pool.map(fetch,SOURCES))
    target=STAGE/"sources/methods_capture.json"
    if target.exists():raise FileExistsError(target)
    target.write_text(json.dumps(dict(captured_utc=datetime.now(timezone.utc).isoformat(),sources=sources),ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(sources,ensure_ascii=False),flush=True)
