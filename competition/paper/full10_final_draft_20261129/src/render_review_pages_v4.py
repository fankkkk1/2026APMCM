"""Render actual manuscript pages for QA; no scientific figure is drawn."""
import hashlib
import json
import re
from pathlib import Path
import pymupdf
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parents[1]


def main():
    pdf=HERE/'Bapmcm26308942.pdf';doc=pymupdf.open(pdf)
    pages=[p.get_text() for p in doc]
    appendix=next(i+1 for i,t in enumerate(pages) if re.search(r'^Appendix A Additional Heat Reconstructions and Totals\s*$',t,re.M))
    chosen=set(range(1,appendix))
    for i,t in enumerate(pages):
        if any(re.search(r'^Table '+str(n)+r'\.\s',t,re.M) for n in range(9,16)):
            chosen.add(i+1);chosen.add(min(i+2,len(pages)))
        if re.search(r'^Appendix B Software and Complete Computational Source\s*$',t,re.M):
            chosen.add(i+1);chosen.add(i+2)
    chosen.add(len(pages))
    out=HERE/'qa/rendered';out.mkdir(exist_ok=True)
    for n in sorted(chosen):
        doc[n-1].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),alpha=False).save(out/f'page_{n:03d}.png')
    for k in range(0,appendix-1,6):
        subset=list(range(k+1,min(k+7,appendix)))
        sheet=Image.new('RGB',(1000,2220),'#cccccc');d=ImageDraw.Draw(sheet)
        for j,n in enumerate(subset):
            im=Image.open(out/f'page_{n:03d}.png');im.thumbnail((485,690))
            x=10+(j%2)*500;y=25+(j//2)*735
            sheet.paste(im,(x,y));d.text((x,y-17),f'Actual PDF page {n}',fill='black')
        sheet.save(out/f'overview_{k//6+1:02d}.png')
    (HERE/'qa/pdf_pages.json').write_text(json.dumps([dict(page=i+1,text=t) for i,t in enumerate(pages)],ensure_ascii=False,indent=2),encoding='utf8')
    receipt=dict(status='RENDERED_FOR_REVIEW',pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
        total_pages=len(pages),non_appendix_pages=appendix-1,rendered_pages=sorted(chosen),
        note='Page rendering/contact sheets for layout QA only; actual scientific assets were drawn/exported in MATLAB.')
    (HERE/'qa/render_receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print(json.dumps(receipt))


if __name__=='__main__':main()
