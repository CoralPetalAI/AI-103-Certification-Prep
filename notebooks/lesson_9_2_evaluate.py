"""Lesson 9.2: score keyword, vector, hybrid and semantic-ranked search on the fifty labeled control-center questions.

The labels are in Datasets/search_relevance_labels.csv, the scores are recall at five and nDCG at five. The script also
runs a filter before and after a vector search, and compares HNSW with an exact search. Lab 9.2 in Resources/ goes
through it step by step:

    python notebooks/lesson_9_2_evaluate.py --save eval_run.json
    python notebooks/lesson_9_2_evaluate.py --compare-vectorizer eval_run.json --save vectorizer_run.json

The second command is optional. It asks a Basic service whose index has the vectorizer (lesson_9_2_search_modes.py
copy), and reads TARGET_ENDPOINT and TARGET_ADMIN_KEY. The first one reads the variables of lesson_9_2_search_modes.py.
"""
import argparse
import csv
import json
import math
import os
import statistics
import time
from collections import OrderedDict
from pathlib import Path

import lesson_9_2_search_modes as sm

LABELS = Path("Datasets/search_relevance_labels.csv")
MODES = {"keyword": sm.keyword, "vector": sm.vector, "hybrid": sm.hybrid, "semantic": sm.semantic}
K = 5


def load_labels():
    qs = OrderedDict()
    for row in csv.DictReader(LABELS.open(encoding="utf-8")):
        q = qs.setdefault(row["query_id"], {"query": row["query"], "grades": {}})
        q["grades"][row["doc_id"]] = int(row["grade"])
    return qs


def doc_id(d):                      # maintenance documents carry their id in the file name: MX-041.pdf -> MX-041
    return Path(d["title"]).stem if d.get("source_type") == "maintenance" else d["title"]


# ---- metrics: did the right documents come back (recall), did the best ones come first (nDCG)
def recall_at(ranked, grades, k=K):
    return len(set(ranked[:k]) & set(grades)) / len(grades)


def ndcg_at(ranked, grades, k=K):
    dcg = sum(grades.get(d, 0) / math.log2(i + 2) for i, d in enumerate(ranked[:k]))
    ideal = sum(g / math.log2(i + 2) for i, g in enumerate(sorted(grades.values(), reverse=True)[:k]))
    return dcg / ideal


def best_rank(ranked, grades):
    best = max(grades, key=grades.get)
    return ranked.index(best) + 1 if best in ranked else None


def run(qs, kind="client"):
    rows = {}
    for qid, q in qs.items():
        t0 = time.perf_counter()
        sm.embed_query(q["query"])                                     # one embedding, reused by 3 modes
        out = {"embed_ms": round((time.perf_counter() - t0) * 1000, 1)}
        for mode, make in MODES.items():
            body = make(q["query"], top=50) if mode == "keyword" else make(q["query"], top=50, kind=kind)
            r, ms = sm.ask(body)
            ranked = [doc_id(d) for d in r["value"]]
            out[mode] = {"ranked": ranked[:10], "best_rank": best_rank(ranked, q["grades"]), "ms": ms,
                         "recall": recall_at(ranked, q["grades"]), "ndcg": ndcg_at(ranked, q["grades"])}
            if mode == "semantic":
                top = r["value"][0]
                out[mode]["top_caption"] = (top.get("@search.captions") or [{}])[0].get("text")
                out[mode]["top_reranker"] = round(top["@search.rerankerScore"], 3)
        rows[qid] = out
    return rows


def summary(rows, qs):
    by_mode = {m: {"recall_at_5": round(statistics.mean(rows[q][m]["recall"] for q in rows), 4),
                   "ndcg_at_5": round(statistics.mean(rows[q][m]["ndcg"] for q in rows), 4),
                   "best_first": sum(rows[q][m]["best_rank"] == 1 for q in rows),
                   "best_in_top5": sum((rows[q][m]["best_rank"] or 99) <= K for q in rows)} for m in MODES}
    hit = lambda q, m: (rows[q][m]["best_rank"] or 99) <= K
    vector_wins = [q for q in rows if hit(q, "vector") and hit(q, "hybrid") and not hit(q, "keyword")]
    keyword_wins = [q for q in rows if hit(q, "keyword") and hit(q, "hybrid") and not hit(q, "vector")]
    up = [q for q in rows if rows[q]["semantic"]["best_rank"] == 1 and rows[q]["hybrid"]["best_rank"] != 1]
    down = [q for q in rows if rows[q]["hybrid"]["best_rank"] == 1 and rows[q]["semantic"]["best_rank"] != 1]
    missed = [q for q in rows if not any(hit(q, m) for m in MODES)]
    # the opener: vector puts the best document first; keyword ranks it lowest (ties: first question id)
    cands = [q for q in rows if rows[q]["vector"]["best_rank"] == 1 and not hit(q, "keyword")]
    opener = max(cands, key=lambda q: (rows[q]["keyword"]["best_rank"] or 99, -int(q[3:]))) if cands else None
    med = lambda m: statistics.median(rows[q][m]["ms"] for q in rows)
    return {"by_mode": by_mode,
            "vector_wins": {"count": len(vector_wins), "ids": vector_wins,
                            "examples": [{"id": q, "query": qs[q]["query"],
                                          "keyword_rank": rows[q]["keyword"]["best_rank"],
                                          "vector_rank": rows[q]["vector"]["best_rank"]} for q in vector_wins]},
            "keyword_wins": {"count": len(keyword_wins), "ids": keyword_wins,
                             "examples": [{"id": q, "query": qs[q]["query"],
                                           "keyword_rank": rows[q]["keyword"]["best_rank"],
                                           "vector_rank": rows[q]["vector"]["best_rank"]} for q in keyword_wins]},
            "semantic_moves": {"moved_to_top": len(up), "moved_off_top": len(down), "ids_up": up, "ids_down": down,
                               "example": ({"id": up[0], "query": qs[up[0]]["query"],
                                            "hybrid_rank": rows[up[0]]["hybrid"]["best_rank"],
                                            "caption": rows[up[0]]["semantic"]["top_caption"],
                                            "reranker": rows[up[0]]["semantic"]["top_reranker"]} if up else None)},
            "missed_by_every_mode": len(missed),          # kept for Lesson 9.3: not shown in 9.2
            "latency_ms": {m: med(m) for m in MODES} | {"embed_question": statistics.median(
                rows[q]["embed_ms"] for q in rows)},
            "opener_query": ({"id": opener, "query": qs[opener]["query"],
                              "best_doc": max(qs[opener]["grades"], key=qs[opener]["grades"].get),
                              "keyword_rank": rows[opener]["keyword"]["best_rank"],
                              "vector_rank": rows[opener]["vector"]["best_rank"]} if opener else None)}


def extras(qs):
    """Filters before and after the vector search; HNSW against exhaustive; hybrid with a source filter."""
    q, flt = "baggage belt", "source_type eq 'call'"
    pre, _ = sm.ask(sm.filters(q, flt, "preFilter"))
    post, _ = sm.ask(sm.filters(q, flt, "postFilter"))
    same, filt = 0, []
    for qid, lab in qs.items():
        body = sm.vector(lab["query"], top=K)
        approx, _ = sm.ask(body)
        body["vectorQueries"][0]["exhaustive"] = True                         # exact neighbors, every vector
        exact, _ = sm.ask(body)
        same += [d["id"] for d in approx["value"]] == [d["id"] for d in exact["value"]]
        hb = sm.hybrid(lab["query"], top=K)
        hb["filter"] = "source_type eq 'maintenance'"
        r, _ = sm.ask(hb)
        ranked = [doc_id(d) for d in r["value"]]
        filt.append((recall_at(ranked, lab["grades"]), ndcg_at(ranked, lab["grades"])))
    return {"filters": {"query": q, "filter": flt, "k": K, "preFilter_count": len(pre["value"]),
                        "postFilter_count": len(post["value"]),
                        "preFilter_titles": [d["title"] for d in pre["value"]]},
            "hnsw_vs_exact_same_top5": same,
            "hybrid_maintenance_filter": {"filter": "source_type eq 'maintenance'",
                                          "recall_at_5": round(statistics.mean(f[0] for f in filt), 4),
                                          "ndcg_at_5": round(statistics.mean(f[1] for f in filt), 4)}}


def compare_vectorizer(qs, rows):
    """On the Basic copy: kind 'text' (the vectorizer embeds) against kind 'vector' (our code embedded)."""
    ep, key = os.environ["TARGET_ENDPOINT"], os.environ["TARGET_ADMIN_KEY"]
    same, ms = 0, []
    for qid, lab in qs.items():
        r, t = sm.ask(sm.vector(lab["query"], top=K, kind="text"), endpoint=ep, key=key)
        ms.append(t)
        same += [doc_id(d) for d in r["value"]] == rows[qid]["vector"]["ranked"][:K]
    return {"service": ep.split("//")[1].split(".")[0], "same_top5": same, "questions": len(qs),
            "median_ms": statistics.median(ms)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", required=True)
    ap.add_argument("--compare-vectorizer", metavar="EVAL_RUN", help="the saved eval run to compare against")
    a = ap.parse_args()
    qs = load_labels()
    if a.compare_vectorizer:                                  # Basic copy only: the vectorizer against our vectors
        rows = json.loads(Path(a.compare_vectorizer).read_text(encoding="utf-8"))["per_question"]
        out = compare_vectorizer(qs, rows)
    else:
        rows = run(qs)
        out = {"questions": len(qs), "labels": sum(len(q["grades"]) for q in qs.values()), "k": K,
               **summary(rows, qs), **extras(qs), "per_question": rows}
    Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("by_mode", "latency_ms", "opener_query") if k in out} or out, indent=1))
