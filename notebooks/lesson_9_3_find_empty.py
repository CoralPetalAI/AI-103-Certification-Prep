"""Lesson 9.3: which maintenance documents did the index of Lab 9.1 store with no text, and which of the fifty labeled
questions can only be answered by one of them?

Run it from the root of your fork, on the Free service and the index of Lab 9.1:

    python notebooks/lesson_9_3_find_empty.py --save empty_docs.json

It reads SEARCH_ENDPOINT and SEARCH_ADMIN_KEY, here those of your Free service, and changes nothing.

`content` isn't filterable (Lesson 9.1 made it searchable only), so the query filters on the kind of document, and the
code checks each one's text.
"""
import argparse
import csv
import json
import os
from collections import defaultdict
from pathlib import Path

import requests

API = "api-version=2026-10-01"
INDEX = "nexa-ops"
LABELS = Path("Datasets/search_relevance_labels.csv")


def search(body):
    r = requests.post(f"{os.environ['SEARCH_ENDPOINT'].rstrip('/')}/indexes/{INDEX}/docs/search?{API}",
                      headers={"api-key": os.environ["SEARCH_ADMIN_KEY"]}, json=body)
    r.raise_for_status()
    return r.json()


# ---- empty content: every maintenance document, then the ones whose text is blank
def find_empty():
    docs = search({"search": "*", "filter": "source_type eq 'maintenance'", "select": "title,content",
                   "top": 1000, "count": True})
    rows = sorted(docs["value"], key=lambda d: d["title"])
    empty = [d["title"] for d in rows if not (d.get("content") or "").strip()]
    return {"maintenance": docs["@odata.count"], "empty": empty, "empty_count": len(empty),
            "empty_by_type": {ext: sum(t.endswith(ext) for t in empty) for ext in (".pdf", ".png")}}


# ---- what it costs: the questions whose every relevant document is one of the empty ones
def only_empty_questions(empty):
    empty_ids = {Path(t).stem for t in empty}
    labels = defaultdict(dict)
    queries = {}
    for row in csv.DictReader(LABELS.open(encoding="utf-8")):
        labels[row["query_id"]][row["doc_id"]] = int(row["grade"])
        queries[row["query_id"]] = row["query"]
    only = [q for q, g in labels.items() if set(g) <= empty_ids]
    return {"questions": len(labels), "only_empty": only, "only_empty_count": len(only),
            "only_empty_queries": {q: queries[q] for q in only}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--save")
    a = ap.parse_args()
    out = find_empty()
    out.update(only_empty_questions(out["empty"]))
    print(json.dumps({k: out[k] for k in ("maintenance", "empty_count", "empty_by_type", "questions",
                                          "only_empty_count")}, indent=1))
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1), encoding="utf-8")
