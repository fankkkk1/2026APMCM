"""Audit numerical traces and exported files; never substitutes for visual review."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument("--directory",type=Path,required=True);args=p.parse_args()
    folder=args.directory.resolve(); target=folder/"mechanical_audit.json"
    if target.exists(): raise FileExistsError(target)
    record=json.loads((folder/"L001.figure_record.json").read_text(encoding="utf-8"))
    source=PROJECT/record["sources"][0]["path"]
    if sha(source)!=record["sources"][0]["sha256"]: raise ValueError("Source drift")
    main_result=json.loads(source.read_text(encoding="utf-8"))
    run=json.loads((folder/"plot_run.json").read_text(encoding="utf-8"))
    with (folder/"coverage_input.csv").open(encoding="utf-8",newline="") as f: rows=list(csv.DictReader(f))
    methods=main_result["methods"]
    expected={}
    for c in main_result["cases"]:
        for i,m in enumerate(methods,1):
            v=c["methods"][m]
            expected[(c["groups"],c["rho"],i)]=[v["empirical_coverage"],*v["coverage_wilson_95_interval"]]
    if len(rows)!=36 or len(run["plotted_rows"])!=36:raise ValueError("Count mismatch")
    for row in rows:
        key=(int(row["groups"]),float(row["rho"]),methods.index(row["method"])+1)
        np.testing.assert_allclose([float(row[k]) for k in ["coverage","mc_low","mc_high"]],expected[key],rtol=0,atol=1e-15)
    for row in run["plotted_rows"]:
        key=(int(row[0]),row[1],int(row[2]))
        np.testing.assert_allclose(row[3:6],expected[key],rtol=0,atol=1e-15)
    png=folder/"L001_cluster_coverage.png"; im=Image.open(png); dpi=im.info["dpi"]
    png_mm=np.array(im.size)/np.array(dpi)*25.4
    svg=folder/"L001_cluster_coverage.svg"; xml=ET.parse(svg).getroot()
    svg_mm=np.array([float(xml.attrib[k].removesuffix("mm")) for k in ["width","height"]])
    names=[e.tag.split("}")[-1] for e in xml.iter()]
    pdf=folder/"L001_cluster_coverage.pdf"; reader=PdfReader(pdf)
    pdf_mm=np.array([float(reader.pages[0].mediabox.width),float(reader.pages[0].mediabox.height)])/72*25.4
    target_mm=np.array([180.,88.])
    for size in [png_mm,svg_mm,pdf_mm]:
        if np.max(np.abs(size-target_mm))>.36: raise ValueError("Size differs by more than one PDF point")
    if min(dpi)<299.99 or names.count("image")!=0: raise ValueError("Resolution/vector issue")
    fonts=[]
    for ref in reader.pages[0]["/Resources"].get("/Font",{}).values():
        font=ref.get_object(); fonts.append({"name":str(font.get("/BaseFont")),"subtype":str(font.get("/Subtype"))})
    if any(f["subtype"]=="/Type3" for f in fonts): raise ValueError("Type3 PDF font")
    result={"status":"PASS_mechanical_only","source_rows_verified":36,"plotted_rows_verified":36,"data_absolute_tolerance":1e-15,
            "png":{"pixels":list(im.size),"dpi":list(dpi),"mm":png_mm.tolist(),"note":"Nominal300dpi; pHYs integer rounding gives299.9994"},
            "svg":{"mm":svg_mm.tolist(),"image_elements":names.count("image"),"text_elements":names.count("text"),"text_editability":"outlined glyphs; edit native FIG or MATLAB source"},
            "pdf":{"mm":pdf_mm.tolist(),"image_count":len(reader.pages[0].images),"fonts":fonts},
            "target_mm":target_mm.tolist(),"physical_size_tolerance_mm":.36,
            "automated_graphics_precheck":run["automated_precheck_issues"],
            "visual_acceptance":"not_established_by_this_script","formal_manuscript_embedding":"not_applicable"}
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__": main()
