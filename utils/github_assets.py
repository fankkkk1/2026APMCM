"""Losslessly package large text artifacts for GitHub, or restore them locally.

Uses only the Python standard library. Original artifacts are never deleted.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "github-assets.json"
BEGIN = "# BEGIN generated lossless GitHub asset exclusions"
END = "# END generated lossless GitHub asset exclusions"
CHUNK = 1024 * 1024


def digest(path: Path, *, compressed: bool = False) -> str:
    result = hashlib.sha256()
    opener = gzip.open if compressed else open
    with opener(path, "rb") as source:
        for block in iter(lambda: source.read(CHUNK), b""):
            result.update(block)
    return result.hexdigest()


def prepare() -> None:
    previous = json.loads(MANIFEST.read_text(encoding="utf-8"))["assets"] if MANIFEST.exists() else []
    candidates = {item["original"] for item in previous}
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
    ).decode("utf-8").split("\0")
    for name in filter(None, names):
        path = ROOT / name
        if path.suffix.lower() in {".svg", ".csv", ".json", ".txt"} and path.stat().st_size >= 20 * 1024 * 1024:
            candidates.add(name)
    assets = []
    for name in sorted(candidates):
        source_path = ROOT / name
        compressed_path = source_path.with_name(source_path.name + ".gz")
        original_hash = digest(source_path)
        prior = next((item for item in previous if item["original"] == name), None)
        if not (prior and compressed_path.exists() and prior["sha256"] == original_hash
                and digest(compressed_path) == prior["compressed_sha256"]):
            if compressed_path.exists():
                raise FileExistsError(f"Refusing to overwrite an existing archive: {compressed_path}")
            with source_path.open("rb") as source, compressed_path.open("xb") as target:
                with gzip.GzipFile(filename="", mode="wb", fileobj=target, compresslevel=3, mtime=0) as archive:
                    for block in iter(lambda: source.read(CHUNK), b""):
                        archive.write(block)
        if digest(compressed_path, compressed=True) != original_hash:
            raise ValueError(f"Round-trip SHA-256 mismatch: {name}")
        if compressed_path.stat().st_size >= 100 * 1024 * 1024:
            raise ValueError(f"Archive exceeds GitHub's file limit: {compressed_path}")
        assets.append({"original": name, "archive": compressed_path.relative_to(ROOT).as_posix(),
                       "bytes": source_path.stat().st_size, "sha256": original_hash,
                       "compressed_bytes": compressed_path.stat().st_size,
                       "compressed_sha256": digest(compressed_path), "round_trip_sha256_verified": True})
        print(f"Verified {len(assets)}/{len(candidates)}: {name}", flush=True)
    MANIFEST.write_text(json.dumps({"format": 1, "compression": "gzip", "assets": assets}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ignore_path = ROOT / ".gitignore"
    ignore = ignore_path.read_text(encoding="utf-8")
    if BEGIN in ignore:
        prefix, remainder = ignore.split(BEGIN, 1)
        _, suffix = remainder.split(END, 1)
        ignore = prefix.rstrip() + "\n" + suffix.lstrip("\n")
    ignore += "\n" + BEGIN + "\n" + "\n".join("/" + item["original"] for item in assets) + "\n" + END + "\n"
    ignore_path.write_text(ignore, encoding="utf-8")
    print(json.dumps({"archives": len(assets), "original_bytes": sum(x["bytes"] for x in assets),
                      "compressed_bytes": sum(x["compressed_bytes"] for x in assets)}))


def restore() -> None:
    assets = json.loads(MANIFEST.read_text(encoding="utf-8"))["assets"]
    for item in assets:
        source_path = (ROOT / item["archive"]).resolve()
        output_path = (ROOT / item["original"]).resolve()
        if not source_path.is_relative_to(ROOT) or not output_path.is_relative_to(ROOT):
            raise ValueError("Manifest path escapes the repository")
        if digest(source_path) != item["compressed_sha256"]:
            raise ValueError(f"Archive SHA-256 mismatch: {source_path}")
        if output_path.exists():
            if digest(output_path) != item["sha256"]:
                raise FileExistsError(f"Refusing to overwrite a different local file: {output_path}")
            continue
        if digest(source_path, compressed=True) != item["sha256"]:
            raise ValueError(f"Content SHA-256 mismatch: {source_path}")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(source_path, "rb") as source, output_path.open("xb") as target:
            for block in iter(lambda: source.read(CHUNK), b""):
                target.write(block)
        if digest(output_path) != item["sha256"]:
            raise ValueError(f"Restored file SHA-256 mismatch: {output_path}")
        print(f"Restored: {item['original']}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "restore"])
    args = parser.parse_args()
    prepare() if args.action == "prepare" else restore()
