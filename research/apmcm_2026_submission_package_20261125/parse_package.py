"""Read the user-supplied archive without executing template content."""
from __future__ import annotations

import hashlib
import json
import stat
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo

import pymupdf as fitz
from docx import Document
from lxml import etree

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
SOURCE = Path(r"C:\Users\DELL\Downloads\2026 APMCM 论文提交规范、论文模板、承诺书.zip")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def unchanged_or_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise RuntimeError(f"Refusing to overwrite changed output: {path}")
    else:
        path.write_bytes(data)


def parse_docx(path: Path, output: Path) -> dict:
    doc = Document(path)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    text_lines = []
    paragraphs = []
    for i, p in enumerate(doc.paragraphs):
        if p.text.strip():
            text_lines.append(f"P{i}: {p.text}")
            paragraphs.append({"paragraph_index": i, "text": p.text,
                               "style": p.style.name, "alignment": str(p.alignment),
                               "runs": [{"text": r.text, "font": r.font.name,
                                         "size_pt": r.font.size.pt if r.font.size else None,
                                         "bold": r.bold} for r in p.runs if r.text]})
    tables = []
    for i, t in enumerate(doc.tables):
        rows = [[c.text for c in row.cells] for row in t.rows]
        tables.append(rows)
        text_lines.append(f"TABLE {i}:\n" + "\n".join(" | ".join(r) for r in rows))
    sections = []
    for i, s in enumerate(doc.sections):
        value = {"index": i}
        for attr in ["page_width", "page_height", "top_margin", "bottom_margin", "left_margin", "right_margin", "header_distance", "footer_distance"]:
            v = getattr(s, attr)
            value[attr + "_mm"] = round(v.mm, 3) if v is not None else None
        value["header"] = [p.text for p in s.header.paragraphs]
        value["first_page_header"] = [p.text for p in s.first_page_header.paragraphs]
        value["footer"] = [p.text for p in s.footer.paragraphs]
        value["different_first_page_header_footer"] = s.different_first_page_header_footer
        sections.append(value)
        text_lines.append(f"SECTION {i}: {json.dumps(value, ensure_ascii=False)}")
    with zipfile.ZipFile(path) as z:
        xml_parts = {n: etree.fromstring(z.read(n)) for n in z.namelist()
                     if n.startswith("word/") and n.endswith(".xml")}
        fields = [{"part": n, "code": x.text}
                  for n, root in xml_parts.items()
                  for x in root.xpath("//w:instrText", namespaces=ns)]
        external_rels = []
        for n in z.namelist():
            if n.endswith(".rels"):
                root = etree.fromstring(z.read(n))
                external_rels.extend({"part": n, "target": r.get("Target"), "type": r.get("Type")}
                                     for r in root if r.get("TargetMode") == "External")
    result = {"paragraphs": paragraphs, "tables": tables, "sections": sections,
              "fields": fields, "external_relationships": external_rels,
              "default_style": {"font": doc.styles['Normal'].font.name,
                                "size_pt": doc.styles['Normal'].font.size.pt if doc.styles['Normal'].font.size else None}}
    output.with_suffix(".txt").write_text("\n\n".join(text_lines) + "\n", encoding="utf-8")
    save_json(output.with_suffix(".json"), result)
    return {"paragraphs": len(paragraphs), "tables": len(tables), "sections": sections}


def parse_pdf(path: Path, output: Path, render: bool = True) -> dict:
    doc = fitz.open(path)
    pages = []
    text_parts = []
    for i, page in enumerate(doc):
        value = {"page": i + 1, "width_pt": page.rect.width, "height_pt": page.rect.height,
                 "text": page.get_text(sort=True)}
        pages.append(value)
        text_parts.append(f"===== PDF PAGE {i + 1} =====\n{value['text']}")
        if render:
            preview = BASE / "previews" / (output.name + f"_p{i+1:02}.png")
            preview.parent.mkdir(parents=True, exist_ok=True)
            page.get_pixmap(matrix=fitz.Matrix(1.35, 1.35), alpha=False).save(preview)
    output.with_suffix(".txt").write_text("\n".join(text_parts), encoding="utf-8")
    save_json(output.with_suffix(".json"), {"metadata": doc.metadata, "page_count": len(doc), "pages": pages})
    return {"page_count": len(doc), "dimensions_pt": [[p["width_pt"], p["height_pt"]] for p in pages]}


def main() -> None:
    source_bytes = SOURCE.read_bytes()
    archive_copy = BASE / "source" / SOURCE.name
    unchanged_or_write(archive_copy, source_bytes)
    old_root = ROOT / "research" / "apmcm_2025_official_templates" / "originals"
    old_by_name = {}
    for p in old_root.rglob("*"):
        if p.is_file():
            old_by_name.setdefault(p.name, []).append(p)
    entries = []
    summaries = []
    with zipfile.ZipFile(archive_copy) as z:
        if z.testzip() is not None:
            raise RuntimeError("Archive CRC test failed")
        files = [f for f in z.infolist() if not f.is_dir()]
        if sum(f.file_size for f in files) > 50_000_000:
            raise RuntimeError("Unexpected archive size")
        paths = [PurePosixPath(f.filename) for f in files]
        common = list(paths[0].parts[:-1])
        while common and not all(list(p.parts[:len(common)]) == common for p in paths):
            common.pop()
        seen = set()
        for f, p in zip(files, paths):
            if p.is_absolute() or any(x in ("..", ".") or ":" in x or "\\" in x for x in p.parts):
                raise RuntimeError(f"Unsafe archive path: {p}")
            if stat.S_ISLNK(f.external_attr >> 16):
                raise RuntimeError(f"Archive symlink: {p}")
            rel = Path(*p.parts[len(common):])
            if rel.as_posix().casefold() in seen:
                raise RuntimeError(f"Duplicate archive output: {rel}")
            seen.add(rel.as_posix().casefold())
            dest = BASE / "originals" / rel
            data = z.read(f)
            unchanged_or_write(dest, data)
            old_candidates = old_by_name.get(rel.name, [])
            row = {"archive_path": f.filename, "saved_path": dest.relative_to(ROOT).as_posix(),
                   "bytes": len(data), "sha256": sha(data), "archive_timestamp": list(f.date_time),
                   "same_name_2025": [{"path": x.relative_to(ROOT).as_posix(), "byte_identical": sha(x.read_bytes()) == sha(data)} for x in old_candidates]}
            entries.append(row)
            output = BASE / "extracted_text" / rel.with_suffix("")
            output.parent.mkdir(parents=True, exist_ok=True)
            if dest.suffix.lower() == ".pdf":
                summaries.append({"file": rel.as_posix(), **parse_pdf(dest, output)})
            elif dest.suffix.lower() == ".docx":
                summaries.append({"file": rel.as_posix(), **parse_docx(dest, output)})
            elif dest.suffix.lower() in (".tex", ".cls", ".cfg"):
                try:
                    content = data.decode("utf-8-sig")
                    encoding = "utf-8-sig"
                except UnicodeDecodeError:
                    content = data.decode("gb18030")
                    encoding = "gb18030"
                output.with_suffix(dest.suffix + ".txt").write_text(content, encoding="utf-8")
                summaries.append({"file": rel.as_posix(), "encoding": encoding, "lines": len(content.splitlines())})
    manifest = {"parsed_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
                "source": str(SOURCE), "source_sha256": sha(source_bytes), "source_bytes": len(source_bytes),
                "provenance": "User-supplied local archive; not independently verified against current organizer download.",
                "removed_common_archive_prefix": "/".join(common),
                "crc_verified": True, "file_count": len(entries), "files": entries}
    save_json(BASE / "source_manifest.json", manifest)
    save_json(BASE / "parse_results.json", summaries)
    print(json.dumps({"source_sha256": manifest["source_sha256"], "file_count": len(entries), "parsed": summaries}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
