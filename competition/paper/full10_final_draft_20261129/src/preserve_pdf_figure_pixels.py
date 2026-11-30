"""Restore the unchanged MATLAB PNG assets after Word's PDF downsampling.

Only image streams are replaced. Page geometry, text, equations, links and
pagination come from the native Word export and are checked to be unchanged.
No figure is redrawn, resampled or upsampled by this script.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np
from PIL import Image
import pymupdf

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pixels(path):return np.asarray(Image.open(path).convert('RGB'))
def text_geometry(d):
    return [[dict(text=s['text'],bbox=s['bbox'],font=s['font'],size=s['size'])
        for b in p.get_text('dict')['blocks'] if 'lines' in b
        for line in b['lines'] for s in line['spans']] for p in d]

def preserve(source,target,structure):
    if target.exists() or target.with_suffix('.fidelity.json').exists():raise FileExistsError(target)
    figs=json.loads(structure.read_text(encoding='utf8'))['figures']
    doc=pymupdf.open(source)
    before=text_geometry(doc);toc=doc.get_toc(simple=False);page_sizes=[tuple(p.rect) for p in doc]
    images=[]
    for i,page in enumerate(doc):
        for im in sorted(page.get_image_info(xrefs=True),key=lambda x:(round(x['bbox'][1],3),x['bbox'][0])):
            images.append((i,im))
    if len(images)!=len(figs):raise ValueError('Figure/image count mismatch')
    if len({im['xref'] for _,im in images})!=len(images):raise ValueError('Shared image requires explicit mapping review')
    records=[]
    for fig,(i,im) in zip(figs,images):
        asset=ROOT/fig['path'];original=pixels(asset)
        old=pymupdf.Pixmap(doc,im['xref'])
        if old.n>3:old=pymupdf.Pixmap(pymupdf.csRGB,old)
        old_array=np.frombuffer(old.samples,dtype=np.uint8).reshape(old.height,old.width,old.n)[:,:,:3]
        # This comparison only verifies the mapping. The resized array is never
        # written into the PDF; the original MATLAB PNG is inserted unchanged.
        reduced=np.asarray(Image.fromarray(original).resize((old.width,old.height),Image.Resampling.LANCZOS))
        error=float(np.sqrt(np.mean((reduced.astype(float)-old_array)**2)))
        if error>25:raise ValueError(f"Image mapping mismatch for Figure {fig['number']}: {error}")
        doc[i].replace_image(im['xref'],filename=str(asset))
        records.append(dict(number=fig['number'],page=i+1,asset=fig['path'],asset_sha256=sha(asset),
            original_pixels=[int(original.shape[1]),int(original.shape[0])],word_export_pixels=[im['width'],im['height']],
            bbox=im['bbox'],mapping_downsampled_rms=error))
    if text_geometry(doc)!=before or doc.get_toc(simple=False)!=toc:raise AssertionError('Non-image content changed before save')
    doc.save(target,garbage=4,deflate=True)
    doc.close()
    final=pymupdf.open(target)
    if text_geometry(final)!=before or [tuple(p.rect) for p in final]!=page_sizes:raise AssertionError('Text/page geometry changed')
    if [(x[0],x[1],x[2]) for x in final.get_toc()]!=[(x[0],x[1],x[2]) for x in toc]:raise AssertionError('TOC changed')
    for r,fig in zip(records,figs):
        page=final[r['page']-1]
        matches=[im for im in page.get_image_info(xrefs=True) if max(abs(a-b) for a,b in zip(im['bbox'],r['bbox']))<1e-6]
        if len(matches)!=1:raise AssertionError('Final placement mismatch')
        im=matches[0];pm=pymupdf.Pixmap(final,im['xref'])
        if pm.n>3:pm=pymupdf.Pixmap(pymupdf.csRGB,pm)
        a=np.frombuffer(pm.samples,dtype=np.uint8).reshape(pm.height,pm.width,pm.n)[:,:,:3]
        original=pixels(ROOT/fig['path'])
        if not np.array_equal(a,original):raise AssertionError('MATLAB pixels changed')
        width=im['bbox'][2]-im['bbox'][0];height=im['bbox'][3]-im['bbox'][1]
        r.update(final_pixels=[im['width'],im['height']],pixel_max_difference=0,
            effective_dpi=min(im['width']/(width/72),im['height']/(height/72)))
        if r['effective_dpi']<299:raise AssertionError('Insufficient effective figure resolution')
    report=dict(status='PASS',word_export=str(source.relative_to(ROOT)),word_export_sha256=sha(source),
        final_pdf=str(target.relative_to(ROOT)),final_pdf_sha256=sha(target),pages=len(final),
        native_word_text_and_pagination_unchanged=True,all_matlab_figure_pixels_exact=True,
        figures=records,method='Lossless replacement of Word-downsampled image streams with the same original MATLAB assets. No resizing or scientific drawing.')
    target.with_suffix('.fidelity.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps({k:report[k] for k in ['status','pages','native_word_text_and_pagination_unchanged','all_matlab_figure_pixels_exact']}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('target',type=Path);p.add_argument('structure',type=Path);a=p.parse_args()
    preserve(a.source.resolve(),a.target.resolve(),a.structure.resolve())
