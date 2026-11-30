"""Build APMCM working documents and a clearly separated synthetic pipeline fixture.

The installed skill has no APMCM profile. Reuse its OMML/table helpers without
applying its CUMCM or MCM/ICM page, language or page-count assumptions.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
SKILL = Path(r"C:\Users\DELL\.codex\skills\math-modeling")
SCRIPTS = SKILL / "tools" / "docx" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from equations import latex2omml
from paper_format import _set_cell_bottom, _set_table_borders


def base_document(team_id="[TEAM_ID]"):
    doc = Document()
    props = doc.core_properties
    props.author = props.last_modified_by = props.comments = props.keywords = ""
    props.title = "APMCM working document"
    props.subject = "Working template; not an official contest template"
    section = doc.sections[0]
    # Professional defaults, not claimed as official requirements.
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(2.54)
    section.left_margin = section.right_margin = Cm(2.54)
    section.header_distance = Cm(1.2)
    for name in (
        "Normal",
        "Title",
        "Subtitle",
        "Heading 1",
        "Heading 2",
        "Heading 3",
        "Caption",
        "Header",
        "Footer",
    ):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(12 if name not in ("Title", "Heading 1") else 14)
        style.font.color.rgb = RGBColor(0, 0, 0)
        fonts = style._element.get_or_add_rPr().get_or_add_rFonts()
        for attribute in list(fonts.attrib):
            if "theme" in attribute.lower():
                del fonts.attrib[attribute]
        for attribute in ("ascii", "hAnsi", "cs"):
            fonts.set(qn("w:" + attribute), "Times New Roman")
        fonts.set(qn("w:eastAsia"), "SimSun")
        for border in style._element.xpath("./w:pPr/w:pBdr"):
            border.getparent().remove(border)
    normal = doc.styles["Normal"].paragraph_format
    normal.line_spacing = 1.15
    normal.space_after = Pt(6)
    for name in ("Heading 1", "Heading 2", "Heading 3"):
        doc.styles[name].paragraph_format.keep_with_next = True
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header.add_run(f"Team #{team_id}   Page ")
    for instruction, fallback, tail in (("PAGE", "1", " of "), ("NUMPAGES", "1", "")):
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), instruction)
        r, t = OxmlElement("w:r"), OxmlElement("w:t")
        t.text = fallback
        r.append(t)
        field.append(r)
        header._p.append(field)
        if tail:
            header.add_run(tail)
    configure_settings(doc)
    return doc


def configure_settings(doc):
    settings = doc.settings.element
    zoom = settings.find(qn("w:zoom"))
    if zoom is not None:
        zoom.set(qn("w:percent"), "100")
    for old in settings.findall(qn("w:updateFields")):
        settings.remove(old)
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.insert_element_before(
        update,
        "w:hdrShapeDefaults",
        "w:footnotePr",
        "w:endnotePr",
        "w:compat",
        "w:docVars",
        "w:rsids",
        "m:mathPr",
    )


def save_new(doc, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Will not overwrite {path}")
    doc.save(path)


def make_table(doc, rows):
    table = doc.add_table(rows=0, cols=len(rows[0]))
    for values in rows:
        for cell, value in zip(table.add_row().cells, values):
            cell.text = str(value)
    _set_table_borders(table)
    first = table.rows[0]._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    first.append(repeat)
    for cell in table.rows[0].cells:
        _set_cell_bottom(cell, "single", "4")
        for run in cell.paragraphs[0].runs:
            run.bold = True
    return table


def build():
    directories = (
        "official_problem",
        "data/raw",
        "data/derived",
        "src",
        "results",
        "figures",
        "logs/repro",
        "paper",
        "private/pledge",
        "ai_usage",
        "templates",
        "submission/checkpoints",
        "validation",
    )
    for name in directories:
        (ROOT / name).mkdir(parents=True, exist_ok=True)
    doc = base_document()
    doc.add_paragraph("[PAPER_TITLE]", "Title")
    doc.add_heading("Abstract", level=1)
    doc.add_paragraph(
        "[WRITE_ABSTRACT_PROBLEM_METHOD_NUMERICAL_RESULTS_AND_LIMITATIONS]"
    )
    doc.add_paragraph("Keywords: [WRITE_KEYWORDS]")
    intro = doc.add_heading("1 Introduction and Problem Restatement", 1)
    intro.paragraph_format.page_break_before = True
    doc.add_paragraph("[WRITE_TASKS_CONSTRAINTS_AND_DELIVERABLES]")
    for heading, text in (
        ("2 Assumptions and Justification", "[WRITE_ASSUMPTIONS_WITH_JUSTIFICATION]"),
        ("3 Notation", "[WRITE_SYMBOLS_DEFINITIONS_AND_UNITS]"),
        (
            "4 Models and Solution",
            "[WRITE_SUBPROBLEM_MODELS_ALGORITHMS_AND_VERIFIED_RESULTS]",
        ),
        (
            "5 Validation and Sensitivity Analysis",
            "[WRITE_BASELINES_ERROR_CHECKS_AND_SENSITIVITY]",
        ),
        (
            "6 Strengths and Limitations",
            "[WRITE_EVIDENCE_BASED_STRENGTHS_AND_LIMITATIONS]",
        ),
        ("7 Conclusion", "[WRITE_CONCLUSIONS_THAT_ANSWER_THE_TASKS]"),
        ("References", "[WRITE_VERIFIABLE_REFERENCES_AND_AI_TOOL_ENTRIES_IF_USED]"),
        (
            "Appendix A Source Code",
            "[WRITE_SOURCE_CODE_ALSO_INCLUDED_IN_SUPPORT_FILES]",
        ),
    ):
        doc.add_heading(heading, 1)
        doc.add_paragraph(text)
    save_new(doc, ROOT / "templates/APMCM_English_Working_Template.docx")

    ai = base_document()
    ai.add_paragraph("AI Tool Use Details", "Title")
    for title in (
        "Tools, Versions and Dates",
        "Purposes and Stages",
        "Key Prompts and Responses",
        "Adopted Content and Human Modifications",
        "Verification, Body Marks and References",
    ):
        ai.add_heading(title, 1)
        ai.add_paragraph("[WRITE_VERIFIED_AI_USE_RECORDS]")
    save_new(ai, ROOT / "templates/AI_Usage_Working_Template.docx")

    # Synthetic fixture is kept outside actual paper/results/support roots.
    smoke = ROOT / "validation/smoke"
    smoke.mkdir(parents=True, exist_ok=True)
    with (smoke / "synthetic_values.csv").open("x", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["x", "x_squared"])
        w.writerows((x, x * x) for x in (1, 2, 3))
    demo = base_document("apmcm2699999")
    demo.core_properties.title = "SYNTHETIC ENVIRONMENT TEST"
    demo.add_paragraph("SYNTHETIC ENVIRONMENT TEST", "Title")
    demo.add_heading("Abstract", 1)
    demo.add_paragraph(
        "This document tests local Word/PDF export, editable mathematics, tables, an image and page fields. "
        "All values are synthetic. The team number is fictitious. This is not a contest solution or a signed pledge."
    )
    p = demo.add_heading("1 Editable Mathematics and Table", 1)
    p.paragraph_format.page_break_before = True
    demo.add_paragraph("The native Word equation below is a rendering fixture.")
    p = demo.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p._p.append(etree.fromstring(latex2omml(r"f(x)=\frac{x^2}{2}+\sqrt{x}")))
    demo.add_paragraph("Table 1. Synthetic arithmetic values.", "Caption")
    make_table(demo, [["x", "x squared"], [1, 1], [2, 4], [3, 9]])
    demo.add_heading("2 Existing Pipeline Image", 1)
    demo.add_picture(
        str(PROJECT / "setup_validation/artifacts/plotly_export.png"), width=Cm(13)
    )
    demo.add_paragraph(
        "Figure 1. Existing environment-validation image, reused only for export testing.",
        "Caption",
    )
    save_new(demo, smoke / "synthetic_export_test.docx")
    return {
        "templates": 2,
        "smoke_docx": str(smoke / "synthetic_export_test.docx"),
        "official_template": False,
        "formal_submission_ready": False,
    }


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
