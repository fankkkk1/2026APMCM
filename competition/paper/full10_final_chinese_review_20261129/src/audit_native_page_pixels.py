"""Compare all scientific-page pixels outside figures with native Word export."""
from pathlib import Path
import json,hashlib
import numpy as np
import pymupdf

HERE=Path(__file__).resolve().parents[1]
scale=2
reports=[]
for label,wordname in [('完整','chinese_word_export.pdf'),('便读','chinese_reading_word_export.pdf')]:
    target=HERE/f'最终论文_中文审查版_{label}.pdf'
    source=HERE/'evidence'/wordname
    a=pymupdf.open(source);b=pymupdf.open(target)
    assert len(a)==len(b)
    pages=[]
    for i in range(34):
        p=a[i];q=b[i]
        x=p.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
        y=q.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
        assert x.width==y.width and x.height==y.height and x.n==y.n
        aa=np.frombuffer(x.samples,dtype=np.uint8).reshape(x.height,x.width,x.n)
        bb=np.frombuffer(y.samples,dtype=np.uint8).reshape(y.height,y.width,y.n)
        mask=np.ones((x.height,x.width),dtype=bool)
        for image in p.get_image_info():
            # One physical point of margin covers antialiasing at clip edges.
            r=pymupdf.Rect(image['bbox'])+(-1,-1,1,1)
            x0=max(0,int(np.floor(r.x0*scale)));x1=min(x.width,int(np.ceil(r.x1*scale)))
            y0=max(0,int(np.floor(r.y0*scale)));y1=min(x.height,int(np.ceil(r.y1*scale)))
            mask[y0:y1,x0:x1]=False
        delta=np.max(np.abs(aa.astype(np.int16)-bb.astype(np.int16)),axis=2)
        differing=int(np.count_nonzero(delta[mask]))
        maximum=int(delta[mask].max())
        pages.append(dict(page=i+1,checked_pixels=int(mask.sum()),different_pixels=differing,max_channel_difference=maximum))
        assert differing==0,(label,i+1,differing,maximum)
    reports.append(dict(copy=label,pdf_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),pages=pages))
    print(json.dumps(dict(copy=label,pages_checked=34,different_pixels=0),ensure_ascii=False),flush=True)
(HERE/'qa/native_page_pixel_fidelity.json').write_text(json.dumps(dict(
    status='PASS',dpi=144,method='Exact RGB pixel comparison outside original native Word figure boxes plus 1 pt antialiasing margin.',
    purpose='Confirm preservation of native Chinese glyph strokes, table rules and all non-figure visual content after MATLAB embedding.',
    copies=reports),ensure_ascii=False,indent=2),encoding='utf8')
