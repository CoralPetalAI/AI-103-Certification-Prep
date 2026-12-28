"""Lesson 10.3: read a month of Nexa Air's indexer runs (Datasets/indexer_runs.csv) the way a monitor should: run
status by day, failed documents by run, the item-level errors, the source library against what reached the index,
the fare groundedness scores next to the failures, and three checks that would have fired.

Run it from the root of your fork, after `python generate_data.py` (no Azure needed). Lab 10.3 in Resources/ goes
through it step by step:

    python notebooks/lesson_10_3_indexer_monitor.py load
    python notebooks/lesson_10_3_indexer_monitor.py snapshot      # how far back the service's own history reaches
    python notebooks/lesson_10_3_indexer_monitor.py status_by_day
    python notebooks/lesson_10_3_indexer_monitor.py failed_by_run
    python notebooks/lesson_10_3_indexer_monitor.py errors
    python notebooks/lesson_10_3_indexer_monitor.py freshness
    python notebooks/lesson_10_3_indexer_monitor.py two_dates
    python notebooks/lesson_10_3_indexer_monitor.py checks

Every time is UTC, as the search service reports it.
"""
import argparse
import json
import re
from pathlib import Path

import pandas as pd

RUNS = Path("Datasets/indexer_runs.csv")
EVAL = Path("Datasets/pilot_eval_scores.csv")
LIBRARY = Path("Datasets/documents/policy")
HISTORY_KEPT = 50                   # Get Indexer Status returns up to the 50 most recent runs (Microsoft Learn)
POLICY = "policy-library-indexer"


def runs():
    r = pd.read_csv(RUNS, keep_default_na=False)
    r["started"] = pd.to_datetime(r["started_utc"], utc=True)
    r["day"] = r["started"].dt.strftime("%Y-%m-%d")
    return r


# ---- what is in the log
def load(r=None):
    r = runs() if r is None else r
    every = {name: round(g["started"].diff().dt.total_seconds().median() / 3600)
             for name, g in r.groupby("indexer")}
    return {"runs": len(r), "first": r["day"].min(), "last": r["day"].max(),
            "by_indexer": r["indexer"].value_counts().to_dict(), "hours_between_runs": every,
            "columns": [c for c in r.columns if c not in ("started", "day")]}


# ---- the service keeps only its 50 most recent runs: how many days is that, per indexer?
def snapshot(r=None):
    every = load(r)["hours_between_runs"]
    return {"history_kept": HISTORY_KEPT,
            "days_remembered": {name: round(HISTORY_KEPT * h / 24, 1) for name, h in every.items()},
            "keep": "save every run you read (run id, start, status, items processed and failed, errors) to your own store"}


def save_runs(status, store):
    """Append the finished runs from one Get Indexer Status response to your own history (a JSON Lines file), once each.
    A run still in progress is skipped: the next read saves it with its final counts."""
    store = Path(store)
    seen = {json.loads(line)["startTime"] for line in store.open()} if store.exists() else set()
    new = [h for h in status.get("executionHistory", [])            # append each run once, to your own store
           if h.get("startTime") not in seen and h.get("status") != "inProgress"]
    with store.open("a") as f:
        for h in sorted(new, key=lambda h: h["startTime"]):
            keep = ("status", "startTime", "endTime", "itemsProcessed", "itemsFailed", "errorMessage", "errors", "warnings")
            f.write(json.dumps({k: h.get(k) for k in keep}) + "\n")
    return len(new)


# ---- the policy library: run status by day, then failed documents by run
def status_by_day(r=None):
    p = (runs() if r is None else r).query("indexer == @POLICY")
    days = p.groupby("day")["status"].value_counts().unstack(fill_value=0)
    bad = p[p["status"] != "success"]
    return {"runs": len(p), "success": int((p["status"] == "success").sum()),
            "not_success": [{"run_id": x.run_id, "started_utc": x.started_utc, "status": x.status, "error": x.error}
                            for x in bad.itertuples()],
            "by_day": {d: row.to_dict() for d, row in days.iterrows()}}


def failed_by_run(r=None):
    p = (runs() if r is None else r).query("indexer == @POLICY")
    failing = p[p["docs_failed"] > 0]
    first = failing.iloc[0]
    return {"runs": len(p), "runs_with_failures": len(failing),
            "first_failing_run": {"run_id": first.run_id, "started_utc": first.started_utc},
            "last_run": p.iloc[-1].started_utc, "failed_per_run": sorted(failing["docs_failed"].unique().tolist()),
            "runs_before": int((p["started"] < first.started).sum()),
            "failed_before": int(p.loc[p["started"] < first.started, "docs_failed"].sum()),
            "failing_runs_status": failing["status"].value_counts().to_dict(),
            "series": p[["started_utc", "docs_failed"]].values.tolist()}


def errors(r=None):
    r = runs() if r is None else r
    e = r[r["error"] != ""]
    return [{"indexer": i, "error": msg, "runs": len(g), "first": g["started_utc"].min(), "last": g["started_utc"].max(),
             "statuses": g["status"].value_counts().to_dict()}
            for (i, msg), g in e.groupby(["indexer", "error"], sort=False)]


# ---- freshness: the source library against what reached the index
def freshness(r=None, library=LIBRARY):
    """The run log names a folder and a count of failed documents; the library says what that folder holds."""
    r = runs() if r is None else r
    p = r.query("indexer == @POLICY")
    last = p.iloc[-1]
    folder = re.search(r"in ([\w-]+)/", last.error).group(1)
    parts = sorted(f.name for f in (library / folder).glob("*.pdf"))
    since = p[p["error"] == last.error]
    return {"folder": folder, "parts_in_library": len(parts), "failed_on_last_run": int(last.docs_failed),
            "failing_since": since["started_utc"].min(), "runs_failing": len(since),
            "missing_from_index": parts if int(last.docs_failed) >= len(parts) else "some: read the errors by key",
            "library_files": sum(1 for f in library.rglob("*") if f.is_file())}


# ---- two dates, one cause: fare groundedness (Lesson 10.2) next to the failed documents
def two_dates(r=None):
    r = runs() if r is None else r
    g = pd.read_csv(EVAL).query("evaluator == 'groundedness' and topic == 'fares'").set_index("date")["score"]
    failed = r.query("indexer == @POLICY").groupby("day")["docs_failed"].max()
    first_fail = failed[failed > 0].index.min()
    return {"first_failing_day": first_fail,
            "groundedness_before": round(g[g.index < first_fail].mean(), 2),
            "groundedness_from": round(g[g.index >= first_fail].mean(), 2),
            "last_day_before": g[g.index < first_fail].index.max(),
            "series": [{"date": d, "groundedness": float(g.get(d)) if d in g.index else None,
                        "failed_docs": int(failed.get(d, 0))} for d in sorted(set(g.index) | set(failed.index))]}


# ---- three checks after every indexer run, against a status-only alert
def checks(r=None, library=LIBRARY):
    r = runs() if r is None else r
    p = r.query("indexer == @POLICY")
    fresh = freshness(r, library)
    status_only = p[p["status"] != "success"]                       # the alert most teams start with
    by_items = p[p["docs_failed"] > 0]                               # check 1: failed documents above zero
    return {"status_only_alerts": len(status_only),
            "status_only_alert_runs": status_only[["run_id", "started_utc", "status"]].values.tolist(),
            "failed_documents_alerts": len(by_items),
            "failed_documents_first": by_items["started_utc"].min(),
            "missing_from_index": len(fresh["missing_from_index"]) if isinstance(fresh["missing_from_index"], list) else None,
            "relevance": "rerun the labeled queries after the run: lesson_10_3_relevance_check.py compare"}


STEPS = {f.__name__: f for f in (load, snapshot, status_by_day, failed_by_run, errors, freshness, two_dates, checks)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=STEPS)
    out = STEPS[ap.parse_args().step]()
    if isinstance(out, dict):
        out = {k: v for k, v in out.items() if k not in ("series", "by_day")}   # the charts' data stays in the run
    print(json.dumps(out, indent=1, default=str))
