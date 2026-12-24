"""Lesson 9.5: the naive receipt extractor, the baseline that the pipeline has to beat.

It reads the OCR text of each receipt (read_run.json, from the read command of lesson_9_5_extract.py) and takes the number
after the word TOTAL on the same line, read as US dollars. No currency, no line items, no checks: that's how a quick script
usually starts. It runs on your computer and costs nothing. Lab 9.5 in Resources/ goes through it:

    python notebooks/lesson_9_5_naive_extract.py read_run.json --save naive_run.json
"""
import argparse
import json
import re
from pathlib import Path

TOTAL = re.compile(r"\bTOTAL\b[^\d\n]*?(\d[\d,]*\.\d\d)", re.IGNORECASE)   # SUBTOTAL has no word break before TOTAL


def naive_total(text):
    """The first number after the word TOTAL on the same line, as US dollars; None when the pattern finds nothing."""
    m = TOTAL.search(text or "")
    return {"total_usd": float(m.group(1).replace(",", "")) if m else None, "currency": "USD"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("read_run")
    ap.add_argument("--save")
    a = ap.parse_args()
    run = json.loads(Path(a.read_run).read_text(encoding="utf-8"))
    out = {"extractor": "naive: the number after TOTAL, read as US dollars",
           "receipts": [{"id": r["id"], **naive_total(r.get("markdown"))} for r in run["receipts"]]}
    found = sum(r["total_usd"] is not None for r in out["receipts"])
    out["found"] = found
    text = json.dumps(out, indent=1)
    if a.save:
        Path(a.save).write_text(text + "\n", encoding="utf-8")
    print(f"{found} of {len(out['receipts'])} receipts: a total found")


if __name__ == "__main__":
    main()
