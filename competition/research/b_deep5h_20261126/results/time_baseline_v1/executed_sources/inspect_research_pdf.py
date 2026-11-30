"""Render document-page QA previews and check saved PDF text geometry.

These are report-page previews, not newly drawn competition figures. Scientific
figures continue to be drawn and exported exclusively in MATLAB.
"""
import argparse
import json
from pathlib import Path
import pymupdf as fitz
from common import ROOT,STAGE,save,digest


def inspect(path,output):
    dest=STAGE/"qa"/output;dest.mkdir(exist_ok=False)
    records=[];issues=[]
    with fitz.open(path) as doc:
        for i,page in enumerate(doc):
            text=page.get_text();objects=page.get_text("dict",clip=fitz.INFINITE_RECT())
            outside=[]
            for block in objects.get("blocks",[]):
                for line in block.get("lines",[]):
                    for span in line.get("spans",[]):
                        b=span["bbox"]
                        if b[0]<-.5 or b[1]<-.5 or b[2]>page.rect.width+.5 or b[3]>page.rect.height+.5:
                            outside.append(dict(text=span["text"],bbox=b))
            imagepath=dest/f"page_{i+1:02d}.png"
            page.get_pixmap(matrix=fitz.Matrix(150/72,150/72),alpha=False).save(imagepath)
            row=dict(page=i+1,characters=len(text),images=len(page.get_images()),
                width_pt=page.rect.width,height_pt=page.rect.height,outside_text=outside,
                preview=str(imagepath.relative_to(ROOT)),preview_sha256=digest(imagepath))
            records.append(row)
            if outside:issues.append(dict(page=i+1,type="text_outside_media_box"))
            if not text.strip() and not row["images"]:issues.append(dict(page=i+1,type="blank_page"))
            if "\ufffd" in text:issues.append(dict(page=i+1,type="replacement_character"))
    save(dest/"checks.json",dict(status="PASS_MECHANICAL" if not issues else "FAIL",pdf=str(path.relative_to(ROOT)),
        pdf_sha256=digest(path),pages=len(records),records=records,issues=issues,
        visual_review="Pending actual reading; geometry checks do not certify layout or scientific meaning"))
    print(dict(status="PASS_MECHANICAL" if not issues else "FAIL",pages=len(records),issues=issues),flush=True)
    if issues:raise RuntimeError("PDF mechanical issues; inspect saved records")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--pdf",required=True);p.add_argument("--output",required=True);a=p.parse_args()
    path=Path(a.pdf)
    if not path.is_absolute():path=ROOT/path
    inspect(path.resolve(),a.output)
