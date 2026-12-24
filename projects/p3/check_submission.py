"""Project #3: the submission check. Run it from the root of your fork before you push, then check the box "I've pushed my notebook".

    python projects/p3/check_submission.py

It checks what would go up with `git add -A`: your four files in projects/p3/ (intake_assistant.py, claims.jsonl,
report.txt, memo.md), claims.jsonl as one JSON object a line, and that no data file, media file or key is in the
commit. Python's standard library only; it reads your files and never changes them. Exit 0 = ready to push.
It does not grade your work: projects aren't graded. The solution unlocks once your box is checked.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

FOLDER = Path("projects/p3")
FILES = ("intake_assistant.py", "claims.jsonl", "report.txt", "memo.md")
DATA_SUFFIXES = {".csv", ".parquet", ".duckdb", ".db", ".zip", ".mp3", ".wav", ".mp4", ".jpg", ".jpeg"}
OURS = re.compile(r"Resources/Score Tracker - \w+\.csv")      # your score tracker of Lesson 12.2: it came with your fork
BIG = 5_000_000                                   # bytes: anything larger is almost certainly data
KEY_PATTERNS = [re.compile(p, re.I) for p in (
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"AccountKey=[A-Za-z0-9+/=]{20,}",
    # a key is a long run of letters with digits in it: a name in your code, like token_provider, isn't one
    r"(api[_-]?key|subscription[_-]?key|access[_-]?key|[A-Z_]*_KEY)\s*[:=]\s*['\"]?(?=[A-Za-z0-9+/=_-]*\d)[A-Za-z0-9+/=_-]{24,}",
    r"Ocp-Apim-Subscription-Key['\"]?\s*[:=]\s*['\"][A-Za-z0-9]{24,}",
)]
ONE_PAGE_WORDS = 500


def going_up():
    """Every file `git add -A` would commit: tracked files plus untracked ones that .gitignore doesn't exclude."""
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout
    return [Path(p) for p in out.splitlines() if p and Path(p).is_file()]


def main():
    errors, notes = [], []
    if subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True).returncode != 0:
        sys.exit("Run this from the root of your fork (a Git repository).")
    for name in FILES:
        f = FOLDER / name
        if not f.is_file() or f.stat().st_size == 0:
            errors.append(f"missing or empty: {f}")
    claims = FOLDER / "claims.jsonl"
    if claims.is_file():
        for i, line in enumerate(claims.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                if not isinstance(json.loads(line), dict):
                    errors.append(f"{claims}, line {i}: not a JSON object")
            except json.JSONDecodeError as e:
                errors.append(f"{claims}, line {i}: not JSON ({e.msg})")
    memo = FOLDER / "memo.md"
    if memo.is_file() and len(memo.read_text(encoding="utf-8").split()) > ONE_PAGE_WORDS:
        notes.append(f"{memo}: more than {ONE_PAGE_WORDS} words; the Director reads one page")
    for f in going_up():
        if OURS.fullmatch(f.as_posix()):
            continue
        parts = {p.lower() for p in f.parts}
        if "datasets" in parts or f.suffix.lower() in DATA_SUFFIXES or f.stat().st_size > BIG:
            errors.append(f"data or media file would go up: {f}")
            continue
        if f.name.startswith(".env") or f.name.endswith(".env"):
            errors.append(f"environment file would go up: {f}")
            continue
        if FOLDER / "saved" in f.parents:
            errors.append(f"saved Azure answers with travelers' names would go up: {f}")
            continue
        if f.stat().st_size < 1_000_000:
            text = f.read_text(encoding="utf-8", errors="ignore")
            if any(p.search(text) for p in KEY_PATTERNS):
                errors.append(f"what looks like a key or secret: {f} (sign in with az login instead)")
    for e in errors:
        print("ERROR ", e)
    for n in notes:
        print("NOTE  ", n)
    print("ready to push" if not errors else f"{len(errors)} problem(s): fix them before you push")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
