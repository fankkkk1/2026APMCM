"""Render actual pages for Chinese review QA, without drawing research figures."""
from pathlib import Path
import hashlib,json,time
import pymupdf
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parents[1]
pdf=HERE/'最终论文_中文审查版_完整.pdf'
d=pymupdf.open(pdf)
out=HERE/'qa/rendered';out.mkdir(exist_ok=True)
sheets=HERE/'qa/proof_sheets';sheets.mkdir(exist_ok=True)
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
records=[]
for i,p in enumerate(d):
    scale=2 if i<36 else 1
    target=out/f'page_{i+1:03d}.png'
    p.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False).save(target)
    records.append(dict(page=i+1,path=target.as_posix(),dpi=scale*72,
                        sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
for k in range(0,len(records),4):
    canvas=Image.new('RGB',(852,1222),'#d6d6d6');draw=ImageDraw.Draw(canvas)
    for j,r in enumerate(records[k:k+4]):
        im=Image.open(r['path']).convert('RGB');im.thumbnail((410,580),Image.Resampling.LANCZOS)
        x=10+(j%2)*426;y=30+(j//2)*606;canvas.paste(im,(x,y))
        draw.text((x,y-22),'PDF page '+str(r['page']),font=font,fill='black')
    canvas.save(sheets/f'sheet_{k//4+1:03d}.jpg',quality=90)
(HERE/'qa/render_manifest.json').write_text(json.dumps(dict(
    status='RENDERED_PENDING_VISUAL_REVIEW',pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
    pages=records,sheets=(len(records)+3)//4),indent=2),encoding='utf8')
print(json.dumps(dict(pages=len(d),sheets=(len(records)+3)//4)))
