"""Inspect existing MATLAB exports and produce QA-only PDF previews."""
from pathlib import Path
import hashlib,json,re
import pymupdf as fitz
from PIL import Image

QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2];OUT=QA/'figure_component_v2';OUT.mkdir(exist_ok=True)
records=[];hashes={}
def bind(p):
 p=Path(p);hashes[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest();return p

for pdf in sorted((STAGE/'figures').glob('*.pdf')):
 stem=pdf.stem;doc=fitz.open(bind(pdf));assert len(doc)==1;page=doc[0]
 png=bind(pdf.with_suffix('.png'));gray=bind(pdf.parent/'_qa'/(stem+'_grayscale.png'))
 svg=bind(pdf.with_suffix('.svg'));native=bind(pdf.with_suffix('.fig'))
 with Image.open(png) as im:
  pixels=list(im.size);dpi=im.info.get('dpi');mode=im.mode
 with Image.open(gray) as im:assert im.size==tuple(pixels);graymode=im.mode
 spans=[s for block in page.get_text('dict')['blocks'] if 'lines'in block for line in block['lines'] for s in line['spans']]
 fonts=page.get_fonts(full=True);sizes=[s['size'] for s in spans if s['text'].strip()]
 width=page.rect.width*25.4/72;height=page.rect.height*25.4/72
 # MATLAB PDF point rounding/normalization yields160.161mm and7.5pt main text.
 # Six-point spans are exponent glyphs; assess their actual readability visually.
 assert abs(width-160)<.3 and pixels[0]>=1889 and min(sizes)>=5.9
 assert all(not any('\u4e00'<=c<='\u9fff' for c in s['text']) for s in spans)
 text='\n'.join(s['text'] for s in spans)
 assert '\ufffd' not in text
 svgt=svg.read_text(encoding='utf8');image_count=len(re.findall(r'<image\b',svgt));text_count=len(re.findall(r'<text\b',svgt))
 # Existing-PDF rasterization for reviewer inspection, not a newly drawn figure.
 page.get_pixmap(matrix=fitz.Matrix(150/72,150/72),alpha=False).save(OUT/(stem+'_pdf150.png'))
 records.append(dict(figure=stem,width_mm=width,height_mm=height,png_pixels=pixels,png_dpi=dpi,png_mode=mode,
  gray_mode=graymode,pdf_font_sizes_pt=sorted(set(round(v,4) for v in sizes)),
  pdf_fonts=[dict(type=f[2],name=f[3],embedded_object=f[0]) for f in fonts],
  pdf_embedded_raster_count=len(page.get_images(full=True)),svg_image_count=image_count,svg_text_elements=text_count,
  searchable_pdf_text=text,preview_path=str((OUT/(stem+'_pdf150.png')).relative_to(ROOT))))
 doc.close()
assert len(records)==14
bind(STAGE/'src/plot_phase1.m');bind(STAGE/'src/plot_phase2.m')
for p in (STAGE/'figure_inputs').glob('*'):
 if p.is_file():bind(p)
for p in [STAGE/'src/prepare_phase1_figures.py',STAGE/'src/prepare_phase2_figures.py',
          STAGE/'logs/figure_contracts_phase1.json',STAGE/'logs/figure_contracts_phase2.json',
          STAGE/'logs/matlab_phase1_final_legendfix.log',STAGE/'logs/matlab_phase2_final_controls.log',
          ROOT/'competition/绘图规定.md',ROOT/'competition/logs/repro/figure.template.json']:
 bind(p)
(OUT/'file_metadata.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
(OUT/'input_hashes.json').write_text(json.dumps(hashes,ensure_ascii=False,indent=2),encoding='utf8')
native=json.loads((OUT/'native_objects.json').read_text(encoding='utf8'))
summary=[]
for fig in native:
 summary.append(dict(file=fig['file'],axes=[dict(title=a['title'],xlim=a['xlim'],ylim=a['ylim'],
  types=[o['type'] for o in a['objects']])for a in fig['axes']]))
print(json.dumps(dict(figures=len(records),files_bound=len(hashes),summary=summary),ensure_ascii=False,indent=2),flush=True)
