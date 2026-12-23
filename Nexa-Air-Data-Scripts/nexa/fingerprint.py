"""File fingerprints used to prove every student generated identical data."""
import hashlib
from pathlib import Path

TEXT = {".csv", ".jsonl", ".json", ".md", ".html"}


def file_fingerprint(path):
    """Row count and SHA-256 of a CSV or JSON Lines file; line endings are normalized so Windows and Mac match."""
    h = hashlib.sha256()
    lines = 0
    with open(path, "rb") as f:
        for line in f:
            h.update(line.rstrip(b"\r\n") + b"\n")
            lines += 1
    rows = lines if Path(path).suffix == ".jsonl" else max(lines - 1, 0)
    return dict(rows=rows, sha256=h.hexdigest())


def folder_fingerprints(csv_dir, tables):
    from .output import table_file
    return {name: file_fingerprint(Path(csv_dir) / table_file(name)) for name in tables}


def document_fingerprint(path):
    """Text files: line-ending-safe hash; PDFs: their bytes; PNG images: their decoded pixels."""
    path = Path(path)
    if path.suffix == ".png":
        from PIL import Image
        with Image.open(path) as im:
            return "px:" + hashlib.sha256(im.convert("L").tobytes()).hexdigest()
    if path.suffix in TEXT:
        return "txt:" + file_fingerprint(path)["sha256"]
    return "bin:" + hashlib.sha256(path.read_bytes()).hexdigest()


def document_fingerprints(out_dir, folder="documents"):
    root = Path(out_dir) / folder
    return {p.relative_to(root).as_posix(): document_fingerprint(p) for p in sorted(root.rglob("*")) if p.is_file()}


def sample_fingerprints(out_dir):
    return document_fingerprints(out_dir, "samples")
