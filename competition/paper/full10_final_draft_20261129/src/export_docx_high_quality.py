"""Export a local DOCX using a separate, hidden instance of existing Microsoft Word.

No installation, existing Word instance, source-file save, or macro execution.
Exports are paired with content hashes; existing output is never overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import pymupdf as fitz
import pythoncom
import win32com.client

PROJECT = Path(__file__).resolve().parents[4]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export(source: Path, output: Path) -> dict:
    source, output = source.resolve(), output.resolve()
    if not source.is_relative_to(PROJECT) or not output.is_relative_to(PROJECT):
        raise ValueError("Source and output must stay inside this project.")
    if source.suffix.lower() != ".docx" or output.suffix.lower() != ".pdf":
        raise ValueError("Only DOCX -> PDF is supported.")
    if not source.is_file():
        raise FileNotFoundError(source)
    binding = output.with_suffix(".export.json")
    temporary = output.with_name(output.stem + ".exporting.pdf")
    if any(p.exists() for p in (output, binding, temporary)):
        raise FileExistsError(
            "Output exists; choose a new version instead of overwriting."
        )
    # Refuse to silently hide comments or revisions in a seemingly clean PDF.
    import zipfile

    from lxml import etree

    with zipfile.ZipFile(source) as z:
        for name in z.namelist():
            if name.startswith("word/") and name.endswith(".xml"):
                xml = etree.fromstring(z.read(name))
                if xml.xpath(
                    "//*[local-name()='comment' or local-name()='ins' or local-name()='del' or local-name()='moveFrom' or local-name()='moveTo']"
                ):
                    raise ValueError(
                        "Resolve document comments/revisions explicitly before export."
                    )
                instructions = " ".join(
                    xml.xpath("//*[local-name()='instrText']/text()")
                )
                if re.search(
                    r"\b(?:DDE|DDEAUTO|INCLUDETEXT|INCLUDEPICTURE|LINK|DATABASE)\b",
                    instructions,
                    re.IGNORECASE,
                ):
                    raise ValueError(
                        "External-data field requires explicit inspection before export."
                    )
    before = sha256(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    app = doc = None
    pythoncom.CoInitialize()
    try:
        app = win32com.client.DispatchEx("Word.Application")
        app.Visible = False
        app.DisplayAlerts = 0
        app.AutomationSecurity = 3  # msoAutomationSecurityForceDisable
        version = str(app.Version)
        doc = app.Documents.Open(
            str(source),
            ConfirmConversions=False,
            ReadOnly=True,
            AddToRecentFiles=False,
            NoEncodingDialog=True,
        )
        doc.Fields.Update()
        doc.Repaginate()
        for section in doc.Sections:
            for header in section.Headers:
                if header.Exists:
                    header.Range.Fields.Update()
            for footer in section.Footers:
                if footer.Exists:
                    footer.Range.Fields.Update()
        doc.Repaginate()
        # No metadata, tracked markup or personal source properties in the PDF.
        doc.ExportAsFixedFormat2(
            str(temporary),
            17,
            OpenAfterExport=False,
            OptimizeFor=0,
            Item=0,
            IncludeDocProps=False,
            KeepIRM=False,
            CreateBookmarks=1,
            DocStructureTags=True,
            BitmapMissingFonts=True,
            OptimizeForImageQuality=True,
        )
    finally:
        try:
            if doc is not None:
                doc.Close(SaveChanges=0)
        finally:
            try:
                if app is not None:
                    app.Quit(SaveChanges=0)
            finally:
                pythoncom.CoUninitialize()
    with fitz.open(temporary) as pdf:
        if pdf.page_count < 1 or pdf.is_encrypted:
            raise ValueError("Invalid Word PDF export.")
        pages = pdf.page_count
        author = (pdf.metadata or {}).get("author", "")
        if author:
            raise ValueError("PDF author metadata is not empty; inspect before using.")
    if sha256(source) != before:
        raise RuntimeError(
            "Source DOCX changed during export; no bound output published."
        )
    temporary.rename(output)
    report = {
        "created_at": datetime.now(UTC).isoformat(),
        "source": source.relative_to(PROJECT).as_posix(),
        "source_sha256": before,
        "pdf_sha256": sha256(output),
        "word_version": version,
        "pages": pages,
        "include_document_properties": False,
        "source_saved": False,
        "export_method": "ExportAsFixedFormat2",
        "optimize_for_image_quality": True,
    }
    binding.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        print(
            json.dumps(export(args.source, args.output), ensure_ascii=False, indent=2)
        )
        return 0
    except Exception as exc:  # noqa: BLE001 -- COM failures must fail closed at the CLI boundary.
        print(f"Export blocked: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
