"""Render actual final PDF pages and proof contact sheets for visual review."""
from pathlib import Path
import hashlib
import json
import time
import pymupdf
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    pdf=HERE/'Bapmcm26308942.pdf';d=pymupdf.open(pdf)
    out=HERE/'qa/rendered_final_v3';out.mkdir(exist_ok=False)
    sheets=HERE/'qa/proof_sheets_final_v3';sheets.mkdir(exist_ok=False)
    rows=[];start=time.perf_counter()
    for i,page in enumerate(d):
        scale=2 if i<36 else 4/3;target=out/f'page_{i+1:03d}.png'
        page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False).save(target)
        rows.append(dict(page=i+1,path=target.as_posix(),sha256=sha(target),dpi=scale*72,words=len(page.get_text('words'))))
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
    for k in range(0,len(rows),4):
        canvas=Image.new('RGB',(852,1222),'#d6d6d6');draw=ImageDraw.Draw(canvas)
        for j,r in enumerate(rows[k:k+4]):
            im=Image.open(r['path']).convert('RGB');im.thumbnail((410,580),Image.Resampling.LANCZOS)
            x=10+(j%2)*426;y=30+(j//2)*606;canvas.paste(im,(x,y))
            draw.text((x,y-22),'PDF page '+str(r['page']),font=font,fill='black')
        canvas.save(sheets/f'sheet_{k//4+1:03d}.jpg',quality=90)
    report=dict(status='RENDERED_PENDING_VISUAL_REVIEW',pdf_sha256=sha(pdf),pages=rows,
        sheets=(len(rows)+3)//4,elapsed_s=time.perf_counter()-start,
        scope='QA renders only; scientific figures remain MATLAB exports.')
    (HERE/'qa/render_manifest_final.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(dict(pages=len(rows),sheets=report['sheets'],elapsed_s=report['elapsed_s'])))

if __name__=='__main__':main()
