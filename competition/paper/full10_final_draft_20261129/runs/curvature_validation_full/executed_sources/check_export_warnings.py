"""Run actual-file figure checks and investigate their concrete export warnings.

No scientific plotting occurs here. Figures are MATLAB exports. Font byte
extraction checks the real Type0 descendant font streams, which a shallow
FontDescriptor lookup may miss. Two declared heatmap rasters are intentional;
their text remains SVG text and the containers are not called all-vector.
"""
import json
import subprocess
import sys
import time
from pathlib import Path
from xml.etree import ElementTree as ET
import pymupdf as fitz
from common import ROOT, STAGE, save, digest


def main():
    started=time.perf_counter()
    skill=Path(r"C:\Users\DELL\.codex\skills\math-modeling")
    folder=STAGE/"figures"
    jobs=[
        [str(skill/"tools/figure/scripts/check_figure.py"),str(folder/"*.png"),str(folder/"*.svg"),str(folder/"*.pdf"),"--strict"],
        [str(skill/"references/roles/编程手/scripts/figure_audit.py"),str(folder),"--questions","q1","q2","q3","--strict"],
    ]
    calls=[]
    for i,job in enumerate(jobs):
        command=[sys.executable,"-B","-X","utf8",*job]
        r=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding="utf8")
        log=STAGE/f"logs/figure_exact_command_{i}_final.log"
        log.write_text(r.stdout+r.stderr,encoding="utf8")
        calls.append(dict(command=command,returncode=r.returncode,log=str(log.relative_to(ROOT)),log_sha256=digest(log)))
        if r.returncode:raise RuntimeError("Actual file-check failure: "+str(log))
    expected={"process_q1_gain_stress","result_q2_clock_profiles"}
    figures=[]
    for p in sorted(folder.glob("*.pdf")):
        fonts=[]
        with fitz.open(p) as d:
            for page in d:
                for row in page.get_fonts(full=True):
                    name,ext,kind,content=d.extract_font(row[0])
                    if not content:raise AssertionError("Unembedded font: "+p.name+"/"+row[3])
                    fonts.append(dict(xref=row[0],name=name,extension=ext,kind=kind,
                                      embedded_bytes=len(content)))
        svg=p.with_suffix(".svg");root=ET.fromstring(svg.read_bytes())
        images=[e for e in root.iter() if e.tag.rsplit("}",1)[-1]=="image"]
        texts=[e for e in root.iter() if e.tag.rsplit("}",1)[-1]=="text"]
        if images and p.stem not in expected:raise AssertionError("Undeclared SVG raster: "+svg.name)
        if not texts:raise AssertionError("No editable SVG text: "+svg.name)
        figures.append(dict(id=p.stem,pdf_sha256=digest(p),svg_sha256=digest(svg),fonts=fonts,
            svg_embedded_image_count=len(images),svg_text_nodes=len(texts),
            raster_explanation="MATLAB imagesc heatmap cells; numeric labels/axes remain text" if images else "No SVG raster image"))
    assert len(figures)==15
    save(STAGE/"logs/repro/export_warning_resolution.json",dict(status="PASS_EXPORT_CHECKS",seconds=time.perf_counter()-started,
        source_sha256=digest(__file__),actual_commands=calls,figure_count=len(figures),figures=figures,
        warnings_closed=[
          "The initial directory passed to a file-oriented checker was a call-scope error; corrected actual-file glob checks retained separately.",
          "ArialMT is embedded in all fifteen native PDFs; extracted nonempty font streams establish this, despite the shallow-checker warning.",
          "The two declared heatmaps intentionally embed color-cell rasters with editable text. No claim of universally all-vector containers is made."],
        limits="Export/provenance checks only; independent data, color/grayscale, final-size and report-embedding review remain separate."))
    print(dict(status="PASS_EXPORT_CHECKS",figures=len(figures),individual_exit_codes=[x["returncode"] for x in calls]),flush=True)


if __name__=="__main__":main()
