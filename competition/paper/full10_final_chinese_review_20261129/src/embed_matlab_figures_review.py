"""Place genuine MATLAB PDF Forms or exact MATLAB PNGs in native Word boxes.

Python does not draw scientific content. Dense figures retain original PNG
pixels; suitable two-dimensional figures reuse the exported MATLAB PDF page.
All native Word words, positions, page sizes, outline and links are retained.
"""
import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image
import pymupdf

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
RASTER_IDS={'raw_q1_coherent_change','process_q1_gain_stress','result_q1_surfaces_1',
            'result_q1_surfaces_2','result_q2_clock_profiles'}

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def signature(word):return (str(word[4]),)+tuple(round(float(x),4) for x in word[:4])
def words(doc):return [Counter(signature(w) for w in p.get_text('words')) for p in doc]
def stream_hashes(doc,page):return [hashlib.sha256(doc.xref_stream(x)).hexdigest() for x in page.get_contents()]
def fonts(doc,page):
    found=[]
    for entry in page.get_fonts(full=True):
        name,ext,kind,blob=doc.extract_font(entry[0]);
        if not blob:raise ValueError('Unembedded figure font: '+name)
        found.append(dict(name=name,format=ext,bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest()))
    return found

def main(source,target,structure):
    for p in [source,target,structure]:p.resolve().relative_to(ROOT.resolve())
    if target.exists() or target.with_suffix('.embedding.json').exists():raise FileExistsError(target)
    entries=json.loads(structure.read_text(encoding='utf8'))['figures']
    d=pymupdf.open(source);native=words(d);sizes=[tuple(p.rect) for p in d];toc=d.get_toc()
    source_links=[p.get_links() for p in d]
    images=[]
    for i,p in enumerate(d):
        images.extend((i,im) for im in sorted(p.get_image_info(xrefs=True),key=lambda x:(round(x['bbox'][1],3),x['bbox'][0])))
    del p  # Do not retain a page alias while reloading a one-page pilot.
    assert len(images)==len(entries)
    # Preserve Word's original drawing state exactly. Redaction rewrites text
    # operators and can alter simulated CJK bold, despite identical word boxes.
    # Neutralize only the unique image-paint operator; retain all q/Q, text,
    # stroke, clipping, transforms and marked-content operators byte-for-byte.
    native_streams={i:{x:d.xref_stream(x) for x in page.get_contents()} for i,page in enumerate(d)}
    removed_paints=[]
    for entry,(i,im) in zip(entries,images):
        png=ROOT/entry['path'];page=d[i];box=pymupdf.Rect(im['bbox'])
        if png.stem in RASTER_IDS:page.replace_image(im['xref'],filename=str(png))
        else:
            names=[x[7] for x in page.get_images(full=True) if x[0]==im['xref']]
            assert len(names)==1,(entry['number'],names)
            pattern=rb'/'+re.escape(names[0].encode('ascii'))+rb'\s+Do\b'
            removed=0
            for x,stream in list(native_streams[i].items()):
                patched,count=re.subn(pattern,lambda m:b' '*len(m.group()),stream)
                if count:
                    d.update_stream(x,patched)
                    native_streams[i][x]=patched
                    removed+=count
            assert removed==1,(entry['number'],removed)
            removed_paints.append(dict(number=entry['number'],page=i+1,image_resource=names[0],operators_removed=removed))
    expected_native_hashes={i:Counter(hashlib.sha256(s).hexdigest() for s in streams.values())
                            for i,streams in native_streams.items()}
    records=[]
    for entry,(i,im) in zip(entries,images):
        png=ROOT/entry['path'];id=png.stem;box=pymupdf.Rect(im['bbox']);mode='png' if id in RASTER_IDS else 'matlab_pdf_form'
        p=d[i]
        if mode=='png':
            arr=Image.open(png);dpi=min(arr.width/(box.width/72),arr.height/(box.height/72))
            assert dpi>=399
            records.append(dict(number=entry['number'],id=id,page=i+1,mode=mode,source_png=png.relative_to(ROOT).as_posix(),
                source_sha256=sha(png),bbox=list(box),effective_dpi=dpi,original_pixels=[arr.width,arr.height]))
        else:
            pdf=png.with_suffix('.pdf');v=pymupdf.open(pdf);assert len(v)==1
            assert len(v[0].get_text().strip())>0,'Vector source has no text; explicit review needed'
            source_fonts=fonts(v,v[0]);source_streams=stream_hashes(v,v[0])
            source_images=v[0].get_image_info();vectorpaths=v[0].get_drawings();assert len(vectorpaths)>0
            existing={x[0] for x in p.get_xobjects()}
            p.show_pdf_page(box,v,0,keep_proportion=True,overlay=True)
            new=[x for x in p.get_xobjects() if x[0] not in existing]
            copied=[dict(xref=x[0],name=x[1],sha256=hashlib.sha256(d.xref_stream(x[0])).hexdigest()) for x in new]
            assert any(x['sha256'] in source_streams for x in copied),'Source MATLAB Form stream was not copied exactly'
            scale=min(box.width/v[0].rect.width,box.height/v[0].rect.height)
            records.append(dict(number=entry['number'],id=id,page=i+1,mode=mode,source_pdf=pdf.relative_to(ROOT).as_posix(),
                source_sha256=sha(pdf),source_streams=source_streams,source_fonts=source_fonts,source_raster_components=len(source_images),
                source_vector_paths=len(vectorpaths),bbox=list(box),proportional_scale=scale,
                source_page_size=[v[0].rect.width,v[0].rect.height],copied_forms=copied,
                keep_proportion=True,source_labels_searchable=True))
            v.close()
        print('Embedded',entry['number'],id,mode,flush=True)
    for i,p in enumerate(d):
        after=Counter(signature(w) for w in p.get_text('words'))
        if native[i]-after:raise AssertionError('Native Word words/positions lost on page'+str(i+1))
    assert sizes==[tuple(p.rect) for p in d] and toc==d.get_toc()
    d.save(target,garbage=4,deflate=True);d.close()
    final=pymupdf.open(target);assert sizes==[tuple(p.rect) for p in final] and toc==final.get_toc()
    for i,p in enumerate(final):
        if native[i]-Counter(signature(w) for w in p.get_text('words')):raise AssertionError('Native text changed after saving')
        assert not expected_native_hashes[i]-Counter(stream_hashes(final,p)),('Native drawing/text stream changed',i+1)
        current=p.get_links()
        before=[(x.get('kind'),tuple(x['from']),x.get('page'),x.get('uri')) for x in source_links[i]]
        after=[(x.get('kind'),tuple(x['from']),x.get('page'),x.get('uri')) for x in current]
        assert before==after,'Link destination or rectangle changed'
    for r in records:
        page=final[r['page']-1]
        if r['mode']=='png':
            candidates=[x for x in page.get_image_info(xrefs=True) if max(abs(a-b) for a,b in zip(x['bbox'],r['bbox']))<.001]
            assert len(candidates)==1
            pm=pymupdf.Pixmap(final,candidates[0]['xref'])
            if pm.n>3:pm=pymupdf.Pixmap(pymupdf.csRGB,pm)
            actual=np.frombuffer(pm.samples,dtype=np.uint8).reshape(pm.height,pm.width,pm.n)[:,:,:3]
            assert np.array_equal(actual,np.asarray(Image.open(ROOT/r['source_png']).convert('RGB')))
            r['pixel_max_difference']=0
        else:
            # Xref numbers can change during garbage collection; bind by content.
            forms=[hashlib.sha256(final.xref_stream(x[0])).hexdigest() for x in page.get_xobjects()]
            assert any(s in forms for s in r['source_streams'])
            embedded_fonts={hashlib.sha256(final.extract_font(x[0])[3]).hexdigest() for x in page.get_fonts(full=True)}
            assert all(x['sha256'] in embedded_fonts for x in r['source_fonts'])
            r['source_form_exact_after_save']=True
    report=dict(status='PASS',source_word_pdf=source.relative_to(ROOT).as_posix(),source_sha256=sha(source),
        final_pdf=target.relative_to(ROOT).as_posix(),final_sha256=sha(target),pages=len(final),
        figures=records,vector_figure_count=sum(r['mode']=='matlab_pdf_form' for r in records),
        png_figure_count=sum(r['mode']=='png' for r in records),native_word_words_positions_preserved=True,
        page_geometry_outline_links_preserved=True,
        native_word_drawing_text_streams_preserved_except_image_paint=True,
        native_stream_hashes_after_image_paint_removal={str(i+1):list(h.elements()) for i,h in expected_native_hashes.items()},
        word_image_paint_operators_removed=removed_paints,
        no_redaction_or_text_operator_rewrite=True,
        limitation='Scientific content originates from MATLAB. Vector Forms may include source raster components; each source is reported. This is not a blanket all-vector or journal acceptance claim.')
    target.with_suffix('.embedding.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps({k:report[k] for k in ['status','pages','vector_figure_count','png_figure_count']}))

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('source',type=Path);a.add_argument('target',type=Path);a.add_argument('structure',type=Path);z=a.parse_args();main(z.source.resolve(),z.target.resolve(),z.structure.resolve())
