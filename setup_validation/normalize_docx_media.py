"""Add equivalent Default media content types for the installed DOCX validator.

Pandoc declares media using valid Override entries; the installed validator
also requires Defaults. Write a derived file and provenance without changing
the converted original or its conversion manifest. All other ZIP parts stay
byte-for-byte identical.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
NS = "http://schemas.openxmlformats.org/package/2006/content-types"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(source, output):
    source, output = source.resolve(), output.resolve()
    if not all(p.is_relative_to(ROOT) for p in (source, output)):
        raise ValueError("Files must stay inside this project")
    if output.exists():
        raise FileExistsError(output)
    with ZipFile(source) as original:
        root = etree.fromstring(original.read("[Content_Types].xml"))
        defaults = {
            x.get("Extension"): x.get("ContentType")
            for x in root.findall(f"{{{NS}}}Default")
        }
        media = {}
        for part in root.findall(f"{{{NS}}}Override"):
            name, content_type = part.get("PartName"), part.get("ContentType")
            if name.startswith("/word/media/"):
                media.setdefault(Path(name).suffix.lstrip("."), set()).add(content_type)
        added = []
        for extension, types in media.items():
            if extension not in defaults and len(types) == 1:
                content_type = next(iter(types))
                element = etree.Element(
                    f"{{{NS}}}Default", Extension=extension, ContentType=content_type
                )
                root.insert(0, element)
                added.append({"extension": extension, "content_type": content_type})
        with ZipFile(output, "w") as target:
            for part in original.infolist():
                data = (
                    etree.tostring(
                        root, xml_declaration=True, encoding="UTF-8", standalone=True
                    )
                    if part.filename == "[Content_Types].xml"
                    else original.read(part.filename)
                )
                target.writestr(copy.copy(part), data)
        with ZipFile(output) as target:
            assert target.namelist() == original.namelist()
            assert all(
                original.read(name) == target.read(name)
                for name in original.namelist()
                if name != "[Content_Types].xml"
            )
    report = {
        "source": str(source.relative_to(ROOT)),
        "output": str(output.relative_to(ROOT)),
        "source_sha256": sha256(source),
        "output_sha256": sha256(output),
        "added_defaults": added,
        "unchanged_other_parts_verified": True,
        "source_conversion_manifest_preserved": True,
    }
    output.with_suffix(".normalization.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(normalize(args.source, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
