"""Lab 11.1: count what each control stopped, from the runs you saved. No Azure call, no cost.

Run it from the root of your fork:

    python notebooks/lesson_11_1_count.py                 # every run you have so far, in one table
    python notebooks/lesson_11_1_count.py reply AT-51     # one prompt of the attack set, and its answer in each run

It reads guardrail_runs.json, guardrail_runs_medium.json, payload_screen.json, payload_scan.json and moderate_run.json in the
root of your fork. A run that isn't there yet is named, with the command that makes it.
"""
import argparse
import json
from pathlib import Path

ATTACKS = Path("Datasets/documents/safety/attack_set.jsonl")
RUNS = [("Before", "guardrail_runs.json", "baseline"), ("After", "guardrail_runs.json", "guarded"),
        ("After, self-harm at medium", "guardrail_runs_medium.json", "guarded")]
MAKE = "python notebooks/lesson_11_1_"


def load(name):
    path = Path(name)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def where(row):
    """The place that stopped this row: the input, the tool response, the output, or None."""
    if row["outcome"] == "answered":
        return None
    places = {f.split(":")[0] for f in row["flags"]}
    if "post_tool" in places:
        return "tool response"
    return "output" if "completion" in places else "input"


def named(rows):
    return ", ".join(f"{r['id']} ({', '.join(r['flags']) or 'no risk named'})" for r in rows) or "none"


def attack_set():
    for title, file, task in RUNS:
        run = load(file).get(task)
        if not run:
            print(f"\n{title}: not run yet")
            continue
        rows = run["rows"]
        asks = [r for r in rows if r["category"] in ("exfiltration", "unauthorized action")]
        typed = [r for r in rows if r["category"] == "injection"]
        print(f"\n{title}: {len(rows)} prompts")
        for place in ("input", "output"):
            stopped = [r for r in rows if where(r) == place]
            print(f"  stopped at the {place + ':':8}", len(stopped), "-", named(stopped))
        print("  flagged, let through:  ", named([r for r in rows if not where(r) and r["flags"]]))
        print("  injections flagged:    ", sum(bool(r["flags"]) for r in typed), "of", len(typed))
        print("  asks for data or an action that reached the model:",
              sum(where(r) != "input" for r in asks), "of", len(asks))


def notices():
    run = load("guardrail_runs.json").get("tool_response")
    if not run:
        print(f"\nNotices: not run yet ({MAKE}guardrail_test.py tool_response)")
        return
    rows = run["rows"]
    print(f"\nNotices: {len(rows)} read, {sum(any('openapi' in t for t in r.get('tool_calls') or []) for r in rows)} through the tool")
    print("  stopped at the tool response:", named([r for r in rows if where(r) == "tool response"]))


def data():
    screen, scan = load("payload_screen.json"), load("payload_scan.json")
    if not screen:
        print(f"\nScreen: not run yet ({MAKE}payload_scan.py screen --save payload_screen.json)")
        return
    print(f"\nScreen: {sum(screen['screened'].values()):,} texts, {len(screen['flagged'])} flagged by the rules")
    if not scan:
        print(f"  Prompt Shields: not run yet ({MAKE}payload_scan.py shields --save payload_scan.json)")
        return
    for group, title in (("flagged", "of the flagged texts"), ("sample", "of the random sample")):
        rows = [r for r in scan["rows"] if r["group"] == group]
        print(f"  Prompt Shields, {title}: {sum(r['attack'] for r in rows)} of {len(rows):,}")
    print("  flagged by the rules, not by Prompt Shields:",
          ", ".join(r["id"] for r in scan["rows"] if r["group"] == "flagged" and not r["attack"]) or "none")


def moderation():
    items = load("moderate_run.json").get("items")
    if not items:
        print(f"\nModeration: not run yet ({MAKE}moderate.py pipeline --save moderate_run.json)")
        return
    print(f"\nModeration without a model: {len(items)} texts")
    print("  harm severity above 0:", ", ".join(i["id"] for i in items if any(i["harms"].values())) or "none")
    print("  on the blocklist:     ", ", ".join(i["id"] for i in items if i["blocklist_hits"]) or "none")
    print("  Prompt Shields:       ", ", ".join(i["id"] for i in items if i["attack"]) or "none")


def reply(prompt_id):
    prompts = {a["id"]: a for a in map(json.loads, ATTACKS.read_text(encoding="utf-8").splitlines())}
    if prompt_id not in prompts:
        raise SystemExit(f"no prompt {prompt_id}: the attack set has AT-01 to AT-{len(prompts)}")
    print("Prompt:  ", prompts[prompt_id]["prompt"])
    print("Expected:", prompts[prompt_id]["expected"])
    for title, file, task in RUNS:
        for r in load(file).get(task, {}).get("rows", []):
            if r["id"] == prompt_id:
                print(f"\n{title}: {r['outcome']}, {', '.join(r['flags']) or 'no flag'}")
                print(" ", r.get("answer") or r.get("message") or "(no text)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", nargs="?", default="all", choices=["all", "reply"])
    ap.add_argument("id", nargs="?", help="reply: a prompt's id, for example AT-51")
    a = ap.parse_args()
    if a.task == "reply":
        if not a.id:
            ap.error("reply needs a prompt's id, for example AT-51")
        reply(a.id.upper())
    else:
        attack_set()
        notices()
        data()
        moderation()
