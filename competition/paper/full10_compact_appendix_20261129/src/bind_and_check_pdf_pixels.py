"""Bind final Form xrefs and verify non-figure rendering against Word export."""
from pathlib import Path
import hashlib,json
import pymupdf
import numpy as np

HERE=Path(__file__).resolve().parents[1]
pdf=HERE/'Bapmcm26308942.pdf';meta=pdf.with_suffix('.embedding.json')
r=json.loads(meta.read_text(encoding='utf8'));d=pymupdf.open(pdf)
for f in r['figures']:
    if f['mode']!='matlab_pdf_form':continue
    objects=[dict(xref=x[0],name=x[1],sha256=hashlib.sha256(d.xref_stream(x[0])).hexdigest()) for x in d[f['page']-1].get_xobjects()]
    for item in f['copied_forms']:
        match=[x for x in objects if x['name']==item['name'] and x['sha256']==item['sha256']]
        assert len(match)==1
        item['pre_save_xref']=item['xref'];item['xref']=match[0]['xref'];item['xref_bound_to_final_pdf']=True
r['copied_form_xrefs_bound_after_final_pdf_save']=True
meta.write_text(json.dumps(r,indent=2),encoding='utf8')
native=pymupdf.open(HERE/'Bapmcm26308942_word_export.pdf');rows=[]
for i in range(34):
    p=native[i];q=d[i];x=p.get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False);y=q.get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False)
    a=np.frombuffer(x.samples,dtype=np.uint8).reshape(x.height,x.width,x.n)
    b=np.frombuffer(y.samples,dtype=np.uint8).reshape(y.height,y.width,y.n)
    assert a.shape==b.shape
    mask=np.ones((x.height,x.width),bool)
    for im in p.get_image_info():
        rect=pymupdf.Rect(im['bbox'])+(-1,-1,1,1)
        x0=max(0,int(np.floor(rect.x0*2)));x1=min(x.width,int(np.ceil(rect.x1*2)))
        y0=max(0,int(np.floor(rect.y0*2)));y1=min(x.height,int(np.ceil(rect.y1*2)))
        mask[y0:y1,x0:x1]=False
    different=int(np.count_nonzero(np.any(a!=b,axis=2)[mask]));assert different==0,(i+1,different)
    rows.append(dict(page=i+1,different_pixels=0,checked_pixels=int(mask.sum())))
(HERE/'qa/native_pixel_fidelity.json').write_text(json.dumps(dict(status='PASS',pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),dpi=144,
    scope='All first 34 pages outside native figure boxes plus a 1 pt antialiasing margin.',pages=rows),indent=2),encoding='utf8')
print('PASS: final Form xrefs bound; all 34 scientific/description pages have zero non-figure pixel differences.')
