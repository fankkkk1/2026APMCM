"""Isolated synthetic tests. No test file is a real pledge or contest submission."""

import json
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import pymupdf as fitz
import pytest
from docx import Document
from docx.oxml import OxmlElement
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import submission as s
from build_templates import base_document

NOW = datetime.fromisoformat("2026-11-27T12:00:00+08:00")


def pdf(
    path,
    *,
    header=True,
    body="Verified arithmetic and independent validation are documented here.",
):
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setAuthor("")
    c.setFont("Times-Roman", 12)
    if header:
        c.drawString(250, 805, "Team #apmcm2699999   Page 1 of 1")
    for i, line in enumerate(
        ("Abstract", body, "Appendix A Source Code", "print(1 + 1)")
    ):
        c.drawString(72, 750 - 35 * i, line)
    c.save()


def bind(root, source, output):
    s.write_json(
        output.with_suffix(".export.json"),
        {
            "source": source.relative_to(root.parent).as_posix(),
            "source_sha256": s.sha256(source),
            "pdf_sha256": s.sha256(output),
        },
    )


@pytest.fixture
def ready(tmp_path):
    root = tmp_path / "synthetic_fixture"
    root.mkdir()
    cfg = {
        "team_id": "apmcm2699999",
        "problem_code": "A",
        "official_problem_codes": ["A"],
        "paper_docx": "paper/manuscript.docx",
        "paper_pdf": "paper/Aapmcm2699999.pdf",
        "pledge": "private/pledge/Aapmcm2699999cns.pdf",
        "ai_used": True,
        "ai_pdf": "ai_usage/AI工具使用详情.pdf",
        "ai_records": "ai_usage/records.jsonl",
        "own_code": True,
        "support_required_by_problem": False,
        "support_files": ["src/run.py"],
        "identity_terms": "private/identity_terms.json",
        "human_review": "private/review.json",
    }
    s.write_json(root / "config.json", cfg)
    for folder in ("rules", "paper", "src", "ai_usage", "private/pledge"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    pdf(
        root / "rules/2026_APMCM_rules_official.pdf",
        body="Unit-test rule fixture only.",
    )
    s.write_json(
        root / "rules/requirements.json",
        {
            "start": "2026-11-26T06:00:00+08:00",
            "deadline": "2026-11-30T09:00:00+08:00",
            "rules_sha256": s.sha256(root / "rules/2026_APMCM_rules_official.pdf"),
        },
    )
    s.write_json(
        root / "private/identity_terms.json", {"names": ["TestMemberPrivateIdentity"]}
    )
    (root / "src/run.py").write_text("print(1 + 1)\n", encoding="utf-8")
    for rel in (cfg["paper_docx"], "ai_usage/details.docx"):
        doc = base_document(cfg["team_id"])
        doc.add_heading("Abstract", 1)
        doc.add_paragraph("Verified calculations for a unit-test fixture.")
        doc.save(root / rel)
    for key in ("paper_pdf", "pledge", "ai_pdf"):
        pdf(root / cfg[key])
    bind(root, root / cfg["paper_docx"], root / cfg["paper_pdf"])
    bind(root, root / "ai_usage/details.docx", root / cfg["ai_pdf"])
    record = dict.fromkeys(s.AI_FIELDS, "Recorded and verified in this isolated test")
    (root / cfg["ai_records"]).write_text(json.dumps(record) + "\n", encoding="utf-8")
    s.write_json(
        root / "ai_usage/details.ai.json",
        {
            "records_sha256": s.sha256(root / cfg["ai_records"]),
            "docx_sha256": s.sha256(root / "ai_usage/details.docx"),
        },
    )
    # Explicit simulated human review is confined to this temporary test workspace.
    report = s.preflight(root, now=NOW)
    s.write_json(
        root / cfg["human_review"],
        {
            "reviewed_at": NOW.isoformat(),
            "sha256": report["review_binding_sha256"],
            "checks": dict.fromkeys(s.REVIEW_CHECKS, True),
        },
    )
    return root, cfg


@pytest.mark.parametrize(
    "name",
    ["../outside.txt", "/absolute.txt", "C:/Users/person/a.txt", "private\\a.txt"],
)
def test_path_escape_rejected(tmp_path, name):
    with pytest.raises(ValueError):
        s.inside(tmp_path, name)


@pytest.mark.parametrize(
    "name",
    [
        "private/pledge/a.pdf",
        "official_problem/data.csv",
        "data/raw/x.csv",
        "validation/x.csv",
        ".venv/x.py",
    ],
)
def test_forbidden_support_roots(tmp_path, name):
    with pytest.raises(ValueError):
        s.support_entries(tmp_path, {"support_files": [name]}, [])


def test_original_data_renamed_is_rejected(tmp_path):
    for folder in ("data/raw", "data/derived"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "data/raw/original.csv").write_text("x,y\n1,2\n")
    (tmp_path / "data/derived/renamed.csv").write_text("x,y\n1,2\n")
    with pytest.raises(ValueError, match="Original problem"):
        s.support_entries(tmp_path, {"support_files": ["data/derived/renamed.csv"]}, [])


@pytest.mark.parametrize(
    "payload",
    ["TestMemberPrivateIdentity", "[WRITE_RESULT]", r"C:\Users\Someone\data.csv"],
)
def test_support_privacy_and_placeholders(tmp_path, payload):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/run.py").write_text(payload)
    with pytest.raises(ValueError):
        s.support_entries(
            tmp_path, {"support_files": ["src/run.py"]}, ["TestMemberPrivateIdentity"]
        )


def test_only_whitelisted_bytes_archived_and_extracted(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "private").mkdir()
    (tmp_path / "src/run.py").write_text("print(1)\n")
    (tmp_path / "private/secret.txt").write_text("not for upload")
    entries = s.support_entries(tmp_path, {"support_files": ["src/run.py"]}, [])
    target = tmp_path / "test.zip"
    result = s.make_support(tmp_path, entries, target)
    assert result["extraction_verified"]
    with zipfile.ZipFile(target) as archive:
        assert set(archive.namelist()) == {"src/run.py", "MANIFEST.sha256.json"}
        assert archive.read("src/run.py") == (tmp_path / "src/run.py").read_bytes()
    with pytest.raises(FileExistsError):
        s.make_support(tmp_path, entries, target)
    assert target.exists()  # rejecting a retry must not delete the old ZIP


def test_changed_support_cannot_be_frozen(tmp_path):
    (tmp_path / "src").mkdir()
    source = tmp_path / "src/run.py"
    source.write_text("print(1)\n")
    entries = s.support_entries(tmp_path, {"support_files": ["src/run.py"]}, [])
    source.write_text("print(2)\n")
    with pytest.raises(ValueError, match="changed"):
        s.make_support(tmp_path, entries, tmp_path / "test.zip")
    assert not (tmp_path / "test.zip").exists()


def test_docx_author_and_revision_are_detected(tmp_path):
    doc = Document()
    doc.core_properties.author = "TestMemberPrivateIdentity"
    doc.add_paragraph("A reviewed paragraph")._p.append(OxmlElement("w:ins"))
    path = tmp_path / "paper.docx"
    doc.save(path)
    issues = s.docx_probe(path, ["TestMemberPrivateIdentity"])["issues"]
    assert any("metadata" in x for x in issues)
    assert any("revisions" in x for x in issues)
    assert any("identity" in x for x in issues)


def test_pdf_missing_header_and_scanned_pages_are_blocked(tmp_path):
    path = tmp_path / "paper.pdf"
    pdf(path, header=False)
    assert any(
        "header" in x for x in s.pdf_probe(path, [], "apmcm2699999", True)["issues"]
    )
    path2 = tmp_path / "scan.pdf"
    with fitz.open() as p:
        p.new_page()
        p.save(path2)
    assert any("OCR" in x for x in s.pdf_probe(path2, [])["issues"])


def test_incomplete_ai_record_is_blocked(tmp_path):
    path = tmp_path / "ai.jsonl"
    path.write_text('{"tool":"Codex","version":null}\n')
    with pytest.raises(ValueError, match="version"):
        s.ai_records(path)


def test_mathml_attachment_is_scanned_and_other_attachment_is_blocked(tmp_path):
    source = tmp_path / "source.pdf"
    pdf(source)
    for name, data, allowed in [
        (
            "equation-1.xml",
            b'<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>',
            True,
        ),
        ("secret.txt", b"private attachment", False),
        (
            "equation-1.xml",
            b'<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>TestMemberPrivateIdentity</mi></math>',
            False,
        ),
    ]:
        output = tmp_path / (str(len(data)) + ".pdf")
        with fitz.open(source) as p:
            p.embfile_add(name, data)
            p.save(output)
        findings = s.pdf_probe(output, ["TestMemberPrivateIdentity"])["issues"]
        assert bool(findings) is not allowed


def test_base_template_settings_order_and_font():
    from docx.oxml.ns import qn

    doc = base_document()
    settings = doc.settings.element
    assert settings.find(qn("w:zoom")).get(qn("w:percent")) == "100"
    assert settings.index(settings.find(qn("w:updateFields"))) < settings.index(
        settings.find(qn("w:compat"))
    )
    assert not doc.styles["Title"]._element.xpath("./w:pPr/w:pBdr")


def test_valid_synthetic_fixture_and_missing_pledge(ready):
    root, cfg = ready
    report = s.preflight(root, now=NOW)
    assert report["status"] == "PASS", report["blockers"]
    (root / cfg["pledge"]).unlink()
    report = s.preflight(root, now=NOW)
    assert report["status"] == "NOT_READY"
    assert any("pledge" in item for item in report["blockers"])


def test_changes_invalidate_review_and_export(ready):
    root, cfg = ready
    doc = Document(root / cfg["paper_docx"])
    doc.add_paragraph("A later edit requires re-export and re-review.")
    doc.save(root / cfg["paper_docx"])
    report = s.preflight(root, now=NOW)
    assert report["status"] == "NOT_READY"
    assert any("re-export" in item for item in report["blockers"])
    assert any("哈希" in item for item in report["blockers"])


def test_precompetition_and_expired_are_not_ready(ready):
    root, _ = ready
    for date in ("2026-11-16T12:00:00+08:00", "2026-11-30T10:00:00+08:00"):
        assert (
            s.preflight(root, now=datetime.fromisoformat(date))["status"] == "NOT_READY"
        )


def test_checkpoint_immutable_and_separate_uploads(ready, monkeypatch):
    root, cfg = ready
    original = s.preflight
    monkeypatch.setattr(s, "preflight", lambda r: original(r, now=NOW))
    result = s.freeze(root, "V1")
    assert result["uploaded"] is False
    checkpoint = root / "submission/checkpoints/V1"
    assert {p.name for p in (checkpoint / "upload").iterdir()} == {
        "Aapmcm2699999.pdf",
        "Aapmcm2699999cns.pdf",
        "Aapmcm2699999fj.zip",
        "AI工具使用详情.pdf",
    }
    assert (checkpoint / "retained/manuscript.docx").exists()
    digest = s.sha256(checkpoint / "CHECKSUMS.json")
    with pytest.raises(FileExistsError):
        s.freeze(root, "V1")
    assert s.sha256(checkpoint / "CHECKSUMS.json") == digest
    # An edit to review-relevant configuration invalidates the recorded approval.
    cfg["official_problem_codes"].append("D")
    s.write_json(root / "config.json", cfg)
    assert original(root, now=NOW)["status"] == "NOT_READY"
