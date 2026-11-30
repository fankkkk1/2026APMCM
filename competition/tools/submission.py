"""Local APMCM preflight and immutable checkpoint tools. Never uploads files.

Exit 0: requested operation passed. Exit 2: blocked/incomplete. Automated checks
are supplemented by explicit, hash-bound team review; no signature is inferred.
"""

# ruff: noqa: BLE001
# Each file/format boundary collects failures into a NOT_READY report. Unknown
# parser errors are blockers rather than reasons to skip that file or pass it.
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import pymupdf as fitz
from lxml import etree
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
}
PLACEHOLDERS = re.compile(
    r"\[(?:TEAM_ID|PAPER_TITLE|WRITE_[A-Z_]+)\]|\bTODO\b|\bTBD\b|待补充|SYNTHETIC ENVIRONMENT TEST",
    re.IGNORECASE,
)
LOCAL_PATH = re.compile(
    r"(?:[A-Z]:[\\/]+(?:Users|Documents and Settings)[\\/]+|file:///|\\\\[A-Za-z0-9_.-]+[\\]+[A-Za-z0-9$_. -]+)",
    re.IGNORECASE,
)
ALLOWED_SUPPORT_ROOTS = ("src", "data/derived", "results", "figures", "logs/repro")
CODE_SUFFIXES = {".py", ".m", ".r", ".jl", ".cpp", ".c", ".ipynb"}
TEXT_SUFFIXES = CODE_SUFFIXES | {
    ".csv",
    ".tsv",
    ".json",
    ".jsonl",
    ".md",
    ".txt",
    ".yaml",
    ".yml",
    ".toml",
    ".dot",
    ".svg",
}
AI_FIELDS = (
    "tool",
    "version",
    "developer",
    "used_on",
    "purpose",
    "prompt",
    "response",
    "adopted",
    "human_modifications",
    "verification",
    "body_locations",
    "reference_entry",
)
REVIEW_CHECKS = (
    "official_rules_problem_and_upload_limits_rechecked",
    "team_id_and_problem_match_registration",
    "identity_terms_complete_and_team_paper_anonymous",
    "paper_english_abstract_first_and_layout_reviewed",
    "models_results_citations_and_sources_verified_by_team",
    "official_pledge_all_members_signed_and_readable",
    "code_in_paper_appendix_and_support_if_used",
    "support_reviewed_no_original_problem_data_or_private_info",
    "ai_records_body_marks_and_references_verified",
)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inside(root: Path, value: str) -> Path:
    """Use project-relative paths and resolve symlinks/junctions before access."""
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError("Use a nonempty project-relative path with forward slashes.")
    rel = PurePosixPath(value)
    if rel.is_absolute() or ".." in rel.parts or str(rel) in (".", ""):
        raise ValueError("Absolute paths and path traversal are forbidden.")
    path = (root / Path(*rel.parts)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Path escapes the competition workspace.")
    return path


def identity_terms(root, cfg):
    content = read_json(inside(root, cfg["identity_terms"]))
    if not isinstance(content, dict) or any(
        not isinstance(v, list) for v in content.values()
    ):
        raise ValueError("Identity term file must contain lists.")
    terms = [
        term.strip()
        for values in content.values()
        for term in values
        if isinstance(term, str) and term.strip()
    ]
    if not terms:
        raise ValueError("Fill the private identity-term lists before formal review.")
    return terms


def text_findings(text, terms):
    result = []
    if PLACEHOLDERS.search(text):
        result.append("unfinished placeholder or synthetic-test marker")
    if LOCAL_PATH.search(text):
        result.append("local user/network path candidate")
    # Never echo private identity values into reports or console output.
    normalized = re.sub(r"\s+", " ", text).casefold()
    if any(re.sub(r"\s+", " ", term).casefold() in normalized for term in terms):
        result.append("configured team identity candidate")
    return result


def docx_probe(path, terms):
    issues, extracted = [], []
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("DOCX ZIP CRC failure")
        document = etree.fromstring(z.read("word/document.xml"))
        for name in z.namelist():
            if not name.endswith((".xml", ".rels")):
                continue
            node = etree.fromstring(z.read(name))
            xml_text = " ".join(node.itertext())
            # Relationship attributes, alt text and field instructions can leak paths.
            attrs = " ".join(
                v for element in node.iter() for v in element.attrib.values()
            )
            extracted.extend((xml_text, attrs))
            if name.startswith("word/"):
                if node.xpath(
                    "//w:ins|//w:del|//w:moveFrom|//w:moveTo|//w:comment", namespaces=NS
                ):
                    issues.append("comments or tracked revisions remain")
                if node.xpath("//w:vanish|//w:webHidden", namespaces=NS):
                    issues.append("hidden text requires explicit inspection/removal")
            if name == "docProps/core.xml":
                for element in node:
                    if (
                        etree.QName(element).localname in ("creator", "lastModifiedBy")
                        and (element.text or "").strip()
                    ):
                        issues.append("nonempty DOCX author/lastModifiedBy metadata")
        if any(n.startswith("word/embeddings/") for n in z.namelist()):
            issues.append("embedded content requires separate inspection")
        for name in z.namelist():
            if re.fullmatch(r"customXml/item[0-9]+\.xml", name):
                node = etree.fromstring(z.read(name))
                if (
                    node.tag
                    != "{http://schemas.openxmlformats.org/officeDocument/2006/bibliography}Sources"
                ):
                    issues.append(
                        "non-bibliography custom XML requires separate inspection"
                    )
    issues.extend(text_findings("\n".join(extracted), terms))
    return {
        "issues": sorted(set(issues)),
        "native_equations": len(document.xpath("//m:oMath", namespaces=NS)),
        "tables": len(document.xpath("//w:tbl", namespaces=NS)),
        "images": len(document.xpath("//w:drawing", namespaces=NS)),
    }


def pdf_probe(path, terms, team_id=None, paper=False):
    issues, texts, sizes = [], [], set()
    with fitz.open(path) as pdf:
        if pdf.is_encrypted or pdf.page_count == 0:
            raise ValueError("PDF must be readable, nonempty and unencrypted")
        pages = pdf.page_count
        metadata = pdf.metadata or {}
        if metadata.get("author", "").strip():
            issues.append("nonempty PDF author metadata")
        issues.extend(text_findings(json.dumps(metadata, ensure_ascii=False), terms))
        for name in pdf.embfile_names():
            data = pdf.embfile_get(name)
            # Word exports accessible MathML attachments for native OMML formulas.
            try:
                math = etree.fromstring(
                    data,
                    parser=etree.XMLParser(resolve_entities=False, no_network=True),
                )
                safe_math = (
                    re.fullmatch(r"equation-[0-9]+\.xml", name)
                    and math.tag == "{http://www.w3.org/1998/Math/MathML}math"
                    and not math.getroottree().docinfo.doctype
                    and all(
                        isinstance(e.tag, str)
                        and e.tag.startswith("{http://www.w3.org/1998/Math/MathML}")
                        for e in math.iter()
                    )
                    and not any(
                        "href" in attr.lower()
                        or attr.lower().startswith("on")
                        or attr.lower() == "src"
                        for e in math.iter()
                        for attr in e.attrib
                    )
                )
            except (etree.XMLSyntaxError, ValueError):
                safe_math = False
            if not safe_math:
                issues.append(
                    "PDF has non-MathML embedded attachments requiring review"
                )
            issues.extend(
                text_findings(
                    name + " " + data.decode("utf-8", errors="replace"), terms
                )
            )
        for i, page in enumerate(pdf):
            text = page.get_text()
            texts.append(text)
            if len(re.sub(r"\s", "", text)) < 30:
                issues.append(
                    f"page {i + 1}: little/no extractable text; manual OCR review required"
                )
            if paper:
                top = page.get_text(
                    clip=fitz.Rect(0, 0, page.rect.width, page.rect.height * 0.16)
                )
                if (
                    not team_id
                    or team_id.casefold() not in re.sub(r"\s", "", top).casefold()
                ):
                    issues.append(f"page {i + 1}: team number missing from top header")
                if not re.search(
                    rf"Page\s*{i + 1}\s*of\s*{pages}\b", top, re.IGNORECASE
                ):
                    issues.append(
                        f"page {i + 1}: expected Page {i + 1} of {pages} at top"
                    )
            for link in page.get_links():
                if link.get("file") or str(link.get("uri", "")).startswith("file:"):
                    issues.append(f"page {i + 1}: local-file link")
            for annotation in page.annots() or []:
                issues.append(
                    f"page {i + 1}: PDF annotation requires explicit review/removal"
                )
                texts.append(json.dumps(annotation.info, ensure_ascii=False))
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        sizes.add(round(span["size"], 1))
        if paper and not re.search(r"\bAbstract\b", texts[0], re.IGNORECASE):
            issues.append("Abstract heading not found on the first page")
    issues.extend(text_findings("\n".join(texts), terms))
    return {
        "issues": sorted(set(issues)),
        "pages": pages,
        "observed_font_sizes_pt": sorted(sizes),
        "text": "\n".join(texts),
    }


def ai_records(path):
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    if not records:
        raise ValueError("AI log is empty")
    for i, entry in enumerate(records, 1):
        for key in AI_FIELDS:
            value = entry.get(key)
            if (
                not isinstance(value, str)
                or not value.strip()
                or PLACEHOLDERS.search(value)
            ):
                raise ValueError(f"AI record {i}: fill {key} from real records")
    return records


def support_entries(root: Path, cfg, terms):
    root = root.resolve()
    files = cfg.get("support_files")
    if not isinstance(files, list) or any(not isinstance(f, str) for f in files):
        raise ValueError("support_files must be an explicit list of file paths")
    if len({s.casefold() for s in files}) != len(files):
        raise ValueError("Duplicate support file paths")
    raw_hashes = set()
    for directory in ("official_problem", "data/raw"):
        for path in (root / directory).rglob("*"):
            if path.is_file():
                resolved = path.resolve()
                if not resolved.is_relative_to(root.resolve()):
                    raise ValueError(
                        "Official/raw input directory contains an escaping link"
                    )
                raw_hashes.add(sha256(resolved))
    entries = []
    for name in files:
        path = inside(root, name)
        rel = path.relative_to(root.resolve()).as_posix()
        if not any(rel.startswith(prefix + "/") for prefix in ALLOWED_SUPPORT_ROOTS):
            raise ValueError(f"Not an allowed support location: {name}")
        if not path.is_file() or any(
            part.startswith(".") or part == "__pycache__"
            for part in path.relative_to(root).parts
        ):
            raise ValueError(f"Support entry is absent, a directory, or cache: {name}")
        if path.suffix.lower() in {
            ".exe",
            ".dll",
            ".zip",
            ".rar",
            ".7z",
            ".pyc",
            ".pyd",
            ".lnk",
        }:
            raise ValueError(
                f"Executable/archive/cache is not a support data file: {name}"
            )
        digest = sha256(path)
        if digest in raw_hashes:
            raise ValueError(
                f"Original problem/raw-data bytes must not be repackaged: {name}"
            )
        issues = text_findings(rel, terms)
        if path.suffix.lower() in TEXT_SUFFIXES:
            issues.extend(text_findings(path.read_text(encoding="utf-8-sig"), terms))
        elif path.suffix.lower() == ".pdf":
            issues.extend(pdf_probe(path, terms)["issues"])
        elif path.suffix.lower() == ".docx":
            issues.extend(docx_probe(path, terms)["issues"])
        # Binary data/images need hash-bound human review; never claim text scanning covers them.
        if issues:
            raise ValueError(f"Support {name}: {', '.join(sorted(set(issues)))}")
        entries.append({"path": name, "sha256": digest, "bytes": path.stat().st_size})
    if (cfg.get("own_code") or cfg.get("support_required_by_problem")) and not entries:
        raise ValueError(
            "Support files are required but the explicit whitelist is empty"
        )
    if cfg.get("own_code") and not any(
        Path(e["path"]).suffix.lower() in CODE_SUFFIXES for e in entries
    ):
        raise ValueError("Self-written source code is missing from the whitelist")
    return entries


def preflight(root: Path, *, now=None):
    root = root.resolve()
    cfg = read_json(root / "config.json")
    rules = read_json(root / "rules/requirements.json")
    issues, metrics, hashes, paths = [], {}, {}, {}
    hashes["config"] = sha256(root / "config.json")
    hashes["rules_requirements"] = sha256(root / "rules/requirements.json")
    now = now or datetime.now(UTC)
    start, deadline = (
        datetime.fromisoformat(rules["start"]),
        datetime.fromisoformat(rules["deadline"]),
    )
    if now < start:
        issues.append("赛题尚未正式发布；当前仅能完成赛前环境演练")
    if now >= deadline:
        issues.append("已过已核验的官方截止时间；该工具不确认逾期提交资格")
    official = root / "rules/2026_APMCM_rules_official.pdf"
    if not official.is_file() or sha256(official) != rules["rules_sha256"]:
        issues.append("官方规则PDF缺失或哈希已变更，须重新核验规则配置")
    team, code = cfg.get("team_id"), cfg.get("problem_code")
    if not isinstance(team, str) or not re.fullmatch(r"apmcm26[0-9]+", team):
        issues.append("填入2026年正式队号 team_id（不得沿用演示队号）")
    if (
        not isinstance(code, str)
        or not re.fullmatch(r"[A-Z]", code)
        or code not in cfg.get("official_problem_codes", [])
    ):
        issues.append("从开赛实际题面填写 official_problem_codes 和 problem_code")
    stem = f"{code}{team}"
    try:
        terms = identity_terms(root, cfg)
        hashes["identity_terms"] = sha256(inside(root, cfg["identity_terms"]))
    except Exception as exc:
        terms = []
        issues.append(f"匿名词库未就绪：{exc}")
    for key in ("paper_docx", "paper_pdf", "pledge") + (
        ("ai_pdf",) if cfg.get("ai_used") else ()
    ):
        try:
            path = inside(root, cfg.get(key))
            if not path.is_file() or path.stat().st_size == 0:
                raise ValueError("missing or empty")
            paths[key] = path
            hashes[key] = sha256(path)
        except Exception as exc:
            issues.append(f"{key} 未就绪：{exc}")
    for key, path in paths.items():
        try:
            if key == "paper_docx":
                if path.suffix.lower() != ".docx":
                    raise ValueError("source must be DOCX")
                probe = docx_probe(path, terms)
            elif key == "pledge":
                if path.stem != stem + "cns" or path.suffix.lower() not in (
                    ".pdf",
                    ".jpg",
                    ".png",
                ):
                    raise ValueError(
                        "official pledge must be named <problem><team>cns.pdf/jpg/png"
                    )
                if path.suffix.lower() == ".pdf":
                    with fitz.open(path) as p:
                        if p.page_count == 0 or p.is_encrypted:
                            raise ValueError("pledge PDF unreadable")
                else:
                    with Image.open(path) as p:
                        p.verify()
                probe = {
                    "issues": [],
                    "signature_verification": "manual review required",
                }
            else:
                expected = stem + ".pdf" if key == "paper_pdf" else "AI工具使用详情.pdf"
                if path.name != expected:
                    raise ValueError(f"wrong filename; expected {expected}")
                probe = pdf_probe(path, terms, team, paper=key == "paper_pdf")
                text = probe.pop("text")
                if (
                    key == "paper_pdf"
                    and cfg.get("own_code")
                    and not re.search(r"\bAppendix\b", text, re.IGNORECASE)
                ):
                    probe["issues"].append("self-written code: Appendix heading absent")
                binding = read_json(path.with_suffix(".export.json"))
                source = (root.parent / binding["source"]).resolve()
                if not source.is_relative_to(root):
                    raise ValueError("export source must be in competition workspace")
                if key == "paper_pdf" and source != paths.get("paper_docx"):
                    raise ValueError("PDF is not bound to configured manuscript DOCX")
                if (
                    binding["source_sha256"] != sha256(source)
                    or binding["pdf_sha256"] != hashes[key]
                ):
                    raise ValueError("DOCX/PDF changed since export; re-export")
                hashes[key + "_export"] = sha256(path.with_suffix(".export.json"))
            metrics[key] = probe
            issues.extend(f"{key}: {s}" for s in probe["issues"])
        except Exception as exc:
            issues.append(f"{key} 检查未通过：{exc}")
    if cfg.get("ai_used"):
        try:
            log = inside(root, cfg["ai_records"])
            records = ai_records(log)
            hashes["ai_records"] = sha256(log)
            metrics["ai_record_count"] = len(records)
            if "ai_pdf" in paths:
                binding = read_json(paths["ai_pdf"].with_suffix(".export.json"))
                source = root.parent / binding["source"]
                provenance = read_json(source.with_suffix(".ai.json"))
                if provenance["records_sha256"] != hashes["ai_records"] or provenance[
                    "docx_sha256"
                ] != sha256(source):
                    raise ValueError(
                        "AI log and AI document changed; rebuild and re-export"
                    )
        except Exception as exc:
            issues.append(f"AI使用记录未就绪：{exc}")
    else:
        issues.append(
            "当前会话已使用AI；本工具不自动生成或认可未使用AI声明，须核对官方适用口径"
        )
    try:
        entries = support_entries(root, cfg, terms)
        for entry in entries:
            hashes["support:" + entry["path"]] = entry["sha256"]
    except Exception as exc:
        entries = []
        issues.append(f"支撑材料未就绪：{exc}")
    try:
        review = read_json(inside(root, cfg["human_review"]))
        if not isinstance(review.get("reviewed_at"), str):
            issues.append("参赛队人工复核日期未填写")
        else:
            datetime.fromisoformat(review["reviewed_at"])
        for check in REVIEW_CHECKS:
            if review.get("checks", {}).get(check) is not True:
                issues.append("人工复核待完成：" + check)
        if review.get("sha256") != hashes or not hashes:
            issues.append(
                "人工复核哈希与当前文件不一致；重新生成待复核清单并由队伍核对"
            )
    except Exception as exc:
        issues.append(f"人工复核清单未就绪：{exc}")
    return {
        "status": "PASS" if not issues else "NOT_READY",
        "checked_at": now.isoformat(),
        "deadline": rules["deadline"],
        "blockers": issues,
        "metrics": metrics,
        "review_binding_sha256": hashes,
        "support_files": entries,
        "team_id": team,
        "problem_code": code,
        "uploaded": False,
    }


def make_support(root: Path, entries, target: Path):
    """Only explicitly reviewed bytes are archived, then actually extracted and hashed."""
    if target.exists():
        raise FileExistsError("Support output exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"files": entries, "original_problem_data_included": False}
    try:
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for entry in entries:
                source = inside(root, entry["path"])
                data = source.read_bytes()
                if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                    raise ValueError("Support source changed since preflight")
                info = zipfile.ZipInfo(entry["path"], date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, data)
            archive.writestr(
                "MANIFEST.sha256.json",
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )
        with tempfile.TemporaryDirectory(
            dir=target.parent, prefix=".unzip-check-"
        ) as directory:
            with zipfile.ZipFile(target) as archive:
                if archive.testzip():
                    raise ValueError("ZIP CRC failure")
                if set(archive.namelist()) != {e["path"] for e in entries} | {
                    "MANIFEST.sha256.json"
                }:
                    raise ValueError("Unexpected ZIP member")
                for name in archive.namelist():
                    inside(
                        Path(directory), name
                    )  # fail before extracting an unsafe member
                archive.extractall(directory)
            for entry in entries:
                if sha256(inside(Path(directory), entry["path"])) != entry["sha256"]:
                    raise ValueError("Extracted ZIP hash mismatch")
        return {
            "sha256": sha256(target),
            "files": len(entries),
            "extraction_verified": True,
        }
    except Exception:
        target.unlink(missing_ok=True)
        raise


def freeze(root: Path, version: str):
    if not re.fullmatch(r"V[1-9][0-9]*", version):
        raise ValueError("Use V1, V2, ...")
    destination = root / "submission/checkpoints" / version
    if destination.exists():
        raise FileExistsError(
            "Existing checkpoint is protected; choose the next version"
        )
    report = preflight(root)
    if report["status"] != "PASS":
        raise ValueError(f"Preflight blocked by {len(report['blockers'])} issue(s)")
    cfg = read_json(root / "config.json")
    stem = cfg["problem_code"] + cfg["team_id"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(dir=destination.parent, prefix=".building-"))
    try:
        upload = stage / "upload"
        retained = stage / "retained"
        upload.mkdir()
        retained.mkdir()
        for key in ("paper_pdf", "pledge", "ai_pdf", "paper_docx"):
            source = inside(root, cfg[key])
            target = (retained if key == "paper_docx" else upload) / source.name
            shutil.copyfile(source, target)
            if sha256(target) != report["review_binding_sha256"][key]:
                raise ValueError("Source changed during freeze")
        if report["support_files"]:
            report["support_zip"] = make_support(
                root, report["support_files"], upload / f"{stem}fj.zip"
            )
        # Configuration and hash-bound records stay local, outside the upload directory.
        write_json(retained / "preflight.json", report)
        shutil.copyfile(root / "config.json", retained / "config.json")
        for key in ("paper_pdf", "ai_pdf"):
            source = inside(root, cfg[key])
            shutil.copyfile(
                source.with_suffix(".export.json"), retained / (key + ".export.json")
            )
        shutil.copyfile(inside(root, cfg["ai_records"]), retained / "ai_records.jsonl")
        inventory = {
            p.relative_to(stage).as_posix(): sha256(p)
            for p in stage.rglob("*")
            if p.is_file()
        }
        write_json(stage / "CHECKSUMS.json", inventory)
        # A final rescan catches changes to logs, whitelist, metadata or review during copy.
        final = preflight(root)
        if (
            final["status"] != "PASS"
            or final["review_binding_sha256"] != report["review_binding_sha256"]
        ):
            raise ValueError("Inputs changed during freeze; checkpoint not published")
        stage.rename(destination)
        return {
            "checkpoint": str(destination),
            "files": len(inventory),
            "uploaded": False,
        }
    except Exception:
        shutil.rmtree(stage)
        raise


def build_ai_docx(root: Path, output: Path):
    from build_templates import base_document, save_new

    cfg = read_json(root / "config.json")
    records_path = inside(root, cfg["ai_records"])
    records = ai_records(records_path)
    if not cfg.get("team_id"):
        raise ValueError("Fill the real team number first")
    output = output.resolve()
    if not output.is_relative_to(root) or output.suffix.lower() != ".docx":
        raise ValueError("AI DOCX must stay in competition workspace")
    if output.with_suffix(".ai.json").exists():
        raise FileExistsError("AI provenance already exists")
    doc = base_document(cfg["team_id"])
    doc.core_properties.title = "AI Tool Use Details"
    doc.add_paragraph("AI Tool Use Details", "Title")
    for i, record in enumerate(records, 1):
        doc.add_heading(f"Record {i}: {record['tool']} ({record['version']})", 1)
        for key in AI_FIELDS:
            p = doc.add_paragraph()
            p.add_run(key.replace("_", " ").title() + ": ").bold = True
            p.add_run(record[key])
    save_new(doc, output)
    write_json(
        output.with_suffix(".ai.json"),
        {"records_sha256": sha256(records_path), "docx_sha256": sha256(output)},
    )
    return {"docx": str(output), "records": len(records), "needs_pdf_export": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("preflight")
    sub.add_parser("prepare-review")
    p = sub.add_parser("freeze")
    p.add_argument("--version", required=True)
    p = sub.add_parser("build-ai-docx")
    p.add_argument("--output", type=Path, default=ROOT / "ai_usage/AI工具使用详情.docx")
    args = parser.parse_args()
    try:
        if args.command in ("preflight", "prepare-review"):
            report = preflight(ROOT)
            write_json(ROOT / "submission/preflight.json", report)
            if args.command == "prepare-review":
                review = {
                    "reviewed_at": None,
                    "sha256": report["review_binding_sha256"],
                    "checks": dict.fromkeys(REVIEW_CHECKS, False),
                }
                write_json(ROOT / "private/review_pending.json", review)
                print(
                    "Wrote private/review_pending.json; every manual check remains false."
                )
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["status"] == "PASS" else 2
        if args.command == "freeze":
            result = freeze(ROOT, args.version)
        else:
            result = build_ai_docx(ROOT, args.output)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
