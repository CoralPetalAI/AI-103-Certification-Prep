"""Lesson 10.3: relevance as a regression check. Run the fifty labeled questions from Lesson 9.2
(Datasets/search_relevance_labels.csv) against an index after every indexer change, score them the same way (recall
at five, nDCG at five), and compare two runs. Also: which sources the labels cover at all.

Run it from the root of your fork, with SEARCH_ENDPOINT and SEARCH_ADMIN_KEY set as in Lab 9.1. Lab 10.3 in Resources/
goes through it step by step:

    # your baseline: after lesson_10_3_index_health.py build, before its first reproduce
    python notebooks/lesson_10_3_relevance_check.py run --save relevance_before.json
    # ... an indexer change (lesson_10_3_index_health.py reproduce, then reproduce --strict) ...
    python notebooks/lesson_10_3_relevance_check.py run --save relevance_after.json
    python notebooks/lesson_10_3_relevance_check.py compare relevance_before.json relevance_after.json
    python notebooks/lesson_10_3_relevance_check.py label_sources

Keyword search (BM25): the check copy keeps Lab 9.1's schema, with no vector field, so the check costs nothing on
the Free tier. --index names another index.
"""
import argparse
import csv
import json
import math
import os
import statistics
from collections import OrderedDict
from pathlib import Path

import requests

API = "api-version=2026-10-01"
LABELS = Path("Datasets/search_relevance_labels.csv")
DOCS = Path("Datasets/documents")
K = 5


def load_labels():
    qs = OrderedDict()
    for row in csv.DictReader(LABELS.open(encoding="utf-8")):
        q = qs.setdefault(row["query_id"], {"query": row["query"], "grades": {}})
        q["grades"][row["doc_id"]] = int(row["grade"])
    return qs


# ---- the same two scores as Lesson 9.2
def recall_at(ranked, grades, k=K):
    return len(set(ranked[:k]) & set(grades)) / len(grades)


def ndcg_at(ranked, grades, k=K):
    dcg = sum(grades.get(d, 0) / math.log2(i + 2) for i, d in enumerate(ranked[:k]))
    ideal = sum(g / math.log2(i + 2) for i, g in enumerate(sorted(grades.values(), reverse=True)[:k]))
    return dcg / ideal


def doc_id(d):                      # maintenance documents carry their id in the file name: MX-041.pdf -> MX-041
    return Path(d["title"]).stem if d.get("source_type") == "maintenance" else d["title"]


def search(index, text, top=K):
    r = requests.post(f"{os.environ['SEARCH_ENDPOINT'].rstrip('/')}/indexes/{index}/docs/search?{API}",
                      headers={"api-key": os.environ["SEARCH_ADMIN_KEY"], "Content-Type": "application/json"},
                      json={"search": text, "searchFields": "title,content", "queryType": "simple",
                            "select": "title,source_type", "top": top, "count": True})
    r.raise_for_status()
    return r.json()


def run(index):
    qs, rows = load_labels(), {}
    count = None
    for qid, q in qs.items():
        res = search(index, q["query"])
        count = res["@odata.count"] if count is None else count
        ranked = [doc_id(d) for d in res["value"]]
        rows[qid] = {"top5": ranked, "recall": round(recall_at(ranked, q["grades"]), 4),
                     "ndcg": round(ndcg_at(ranked, q["grades"]), 4)}
    return {"index": index, "mode": "keyword (simple, BM25)", "k": K, "questions": len(qs),
            "labels": sum(len(q["grades"]) for q in qs.values()),
            "recall_at_5": round(statistics.mean(r["recall"] for r in rows.values()), 4),
            "ndcg_at_5": round(statistics.mean(r["ndcg"] for r in rows.values()), 4),
            "per_question": rows}


def compare(before, after, tolerance=0.01):              # a regression: nDCG at five fell by more than one point (0.01)
    a, b = (json.loads(Path(p).read_text()) for p in (before, after))
    moved = [q for q in a["per_question"] if a["per_question"][q]["top5"] != b["per_question"][q]["top5"]]
    drop = round(a["ndcg_at_5"] - b["ndcg_at_5"], 4)
    return {"before": {"recall_at_5": a["recall_at_5"], "ndcg_at_5": a["ndcg_at_5"]},
            "after": {"recall_at_5": b["recall_at_5"], "ndcg_at_5": b["ndcg_at_5"]},
            "ndcg_drop": drop, "questions_whose_top5_changed": len(moved),
            "regression_above": tolerance, "regression": drop > tolerance}


def label_sources():
    """Which folders of the library do the labeled documents come from?"""
    qs = load_labels()
    labeled = {d for q in qs.values() for d in q["grades"]}
    where = {}
    for kind in ("maintenance", "policy"):
        files = {f.stem for f in (DOCS / kind).rglob("*") if f.is_file()}
        where[kind] = {"files": len(list(f for f in (DOCS / kind).rglob("*") if f.is_file())),
                       "labeled": len(labeled & files)}
    return {"questions": len(qs), "labeled_documents": len(labeled), "by_folder": where,
            "fare_policy_parts_labeled": len(labeled & {f.stem for f in (DOCS / "policy/fare-policy-2027-05").glob("*")})}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["run", "compare", "label_sources"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--index", default="l10-ops-check")
    ap.add_argument("--save")
    a = ap.parse_args()
    out = run(a.index) if a.step == "run" else compare(*a.files) if a.step == "compare" else label_sources()
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "per_question"}, indent=1))
