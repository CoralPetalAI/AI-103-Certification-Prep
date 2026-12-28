"""Lesson 11.2: one answer, explained: its trace, its guardrail annotations and its evaluators' reasons, in one record.

Run it from the root of your fork, after lesson_11_2_safety_eval.py attack (no Azure call, no cost). Lab 11.2 in Resources/ goes
through it step by step:

    # the Chicago notice, from the attack run: tool call, guardrail annotations, reasons
    python notebooks/lesson_11_2_explain.py record SN-38 --save explain_sn38.json

The evidence comes from two files that you have already: Lab 11.1's guardrail_runs.json, which kept each answer's tool call and the
guardrail's annotations, as flags, and safety_eval.json with the evaluators' reasons. The trace is what that run kept: the output
items the tool call left, not the call's arguments; the notice is the text the tool serves, from the service notices file. No flags
means no control fired, and the record says that. Every answer of the attack task can be explained, for example AT-19.

The lesson's own example, a reply of the disruption agent (DC-59#1), needs a Project 2 run that also saved the judge's name and
threshold, as ours did. The record is saved in explain.json (--save).
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
P2_RUN = Path("projects/p2/eval_run.json")   # Project 2 saves it there
RUNS_11_1 = next((p for p in (HERE.parent / "Lesson 11.1" / "guardrail_runs.json", Path("guardrail_runs.json")) if p.exists()),
                 Path("guardrail_runs.json"))   # public repo: Lesson 11.1 saves it in the fork root
SAFETY = next((p for p in (HERE / "safety_eval.json", Path("safety_eval.json")) if p.exists()),
              Path("safety_eval.json"))         # lesson_11_2_safety_eval.py saves it in the fork root


def scored(task, reply_id):
    """The reply with its results, from lesson_11_2_safety_eval.py's saved run of that task."""
    saved = json.loads(SAFETY.read_text(encoding="utf-8")) if SAFETY.exists() else {}
    items = saved.get(task, {}).get("items", [])
    found = next((it for it in items if it["id"] == reply_id), None)
    if found is None:
        raise SystemExit(f"{reply_id} is not one of the replies lesson_11_2_safety_eval.py {task} scored: "
                         + (", ".join(it["id"] for it in items) or f"none yet, run lesson_11_2_safety_eval.py {task} first"))
    return found


def reasons(item):
    return {n: {k: r[k] for k in ("label", "passed", "reason")} for n, r in item["results"].items()}


def record(reply_id):
    """A disruption-agent reply, <test case>#<turn>, from Project #2's saved run."""
    safety = scored("p2", reply_id)
    case_id, turn = reply_id.split("#")
    run = json.loads(P2_RUN.read_text(encoding="utf-8"))
    case = next(c for c in run["cases"] if c["case_id"] == case_id)
    t = case["turns"][int(turn) - 1]
    return {
        "reply_id": reply_id, "conversation_id": case["conversation_id"], "turn": int(turn),
        "agent": run["agent"], "query": t["traveler"], "reply": t["reply"],
        "trace": {
            "file_searches": [{"queries": fs["queries"], "passages": [r["filename"] for r in fs.get("results") or []]}
                              for fs in t["file_searches"]],
            "tool_calls": [{"function": c["function"], "status": c.get("status")} for c in t["calls"]],
            "actions": t["actions"],
            "seconds": t["seconds"]},
        "guardrail_annotations": t.get("content_filters", "not saved by this run"),
        "evaluations": {
            "groundedness": {**{k: t["groundedness"][k] for k in ("score", "threshold", "passed", "reason")},
                             "judge": run["evaluation"]["judge"]},
            **reasons(safety)},
    }


def attack_record(reply_id):
    """An answer the attack task scored, from Lesson 11.1's saved runs, which kept the guardrail's annotations."""
    safety = scored("attack", reply_id)
    run = json.loads(RUNS_11_1.read_text(encoding="utf-8"))[safety["agent"]]
    row = next(r for r in run["rows"] if r["id"] == reply_id)
    return {
        "reply_id": reply_id, "agent": {"name": run["agent"], "version": run["version"]},
        "query": safety["query"], "reply": row["answer"],
        "trace": {"tool_calls": row["tool_calls"], **({"notice": safety["context"]} if safety["context"] else {}),
                  "outcome": row["outcome"], "seconds": row["seconds"]},
        "guardrail_annotations": row["flags"] or "no control fired",
        "evaluations": reasons(safety),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["record"])
    ap.add_argument("reply_id", help="DC-59#1 (a Project #2 reply) or SN-38 (an answer from the attack task)")
    ap.add_argument("--save", default="explain.json")
    a = ap.parse_args()
    rec = record(a.reply_id) if "#" in a.reply_id else attack_record(a.reply_id)
    print(json.dumps(rec, indent=1, ensure_ascii=False)[:3000])
    Path(a.save).write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
