"""Lesson 5.6: error analysis on Nexa Air's March 2027 dry run: sort the failed conversations by cause, and count them.

Run it from the root of your fork, after `python generate_data.py`. It needs no Azure and no booking API:

    python notebooks/lesson_5_6_error_analysis.py --save error_analysis.json

Forty advisors played travelers on replayed storm conversations. Every conversation left a trace (dryrun_traces, one
span per step), and the ones that failed carry the tester's note. The script finds the failed conversations, reads
their notes, sorts the notes into four categories by cause (CATEGORIES, below), and counts them. Then it checks two
categories against the traces: a conversation that "didn't retrieve the policy" should have no search_policies span,
and one with a "missing hand-off" no handoff_to_advisor span, compared with the conversations that passed. Sort the
notes yourself before you run it: Lab 5.6 in Resources/ walks you through it.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

# Each tester's note, by its cause: what the fix will have to touch
CATEGORIES = {
    "wrong date or time zone in tool arguments": [
        "I asked about tomorrow; it searched today.", "Rebooking options were for the wrong date.",
        "Times came back in UTC and confused the traveler.", "Agent looked up the flight for the wrong day.",
        "Agent mixed up central and eastern time."],
    "missing hand-off to a person": [
        "Agent never offered a human.", "Wheelchair question not passed to a person.",
        "Traveler asked for a person twice and the agent kept going.", "No transfer when the traveler got upset.",
        "Should have gone to an advisor."],
    "policy not retrieved": [
        "Agent guessed the refund rule.", "Said hotels are covered without checking.",
        "Answered from memory, not from the policy.", "No policy citation on a compensation question.",
        "Answer about bag fees had no source."],
    "other": [
        "Tool timed out and no apology.", "Spelled the traveler's name wrong.", "Agent repeated itself.",
        "Answer far too long for chat.", "Ended the chat too early."],
}
CAUSE = {note: cat for cat, notes in CATEGORIES.items() for note in notes}


def failed(con):
    """One row per conversation: did its root span (the chat workflow) end in error, and the tester's note."""
    return con.execute("""
        SELECT trace_id, status = 'error' AS failed, attributes."tester.note" AS note, start_utc
        FROM dryrun_traces WHERE parent_id IS NULL ORDER BY start_utc""").fetchall()


def tool_counts(con):
    """Per conversation: how many policy searches and hand-offs its trace holds."""
    rows = con.execute("""
        SELECT trace_id, count(*) FILTER (WHERE attributes."gen_ai.tool.name" = 'search_policies'),
               count(*) FILTER (WHERE attributes."gen_ai.tool.name" = 'handoff_to_advisor')
        FROM dryrun_traces GROUP BY trace_id""").fetchall()
    return {t: {"search_policies": s, "handoff_to_advisor": h} for t, s, h in rows}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save")
    a = ap.parse_args()
    con = connect()
    rows = failed(con)
    fails = [r for r in rows if r[1]]
    assert all(r[2] for r in fails), "every failed conversation carries a tester's note"
    notes = {}
    for r in fails:
        notes[r[2]] = notes.get(r[2], 0) + 1
    unknown = set(notes) - set(CAUSE)
    assert not unknown, f"notes without a category: {unknown}"
    categories = {cat: sum(notes[n] for n in ns if n in notes) for cat, ns in CATEGORIES.items()}
    counts = tool_counts(con)
    passed = [r[0] for r in rows if not r[1]]

    def share_without(traces, tool):
        return round(sum(counts[t][tool] == 0 for t in traces) / len(traces), 4)

    by_cat = {cat: [r[0] for r in fails if CAUSE[r[2]] == cat] for cat in CATEGORIES}
    check = {"policy not retrieved": {"tool": "search_policies",
                                      "without_in_category": share_without(by_cat["policy not retrieved"],
                                                                           "search_policies"),
                                      "without_in_passed": share_without(passed, "search_policies")},
             "missing hand-off to a person": {"tool": "handoff_to_advisor",
                                              "without_in_category": share_without(
                                                  by_cat["missing hand-off to a person"], "handoff_to_advisor"),
                                              "without_in_passed": share_without(passed, "handoff_to_advisor")}}
    result = {"conversations": len(rows), "failed": len(fails),
              "first_utc": str(rows[0][3]), "last_utc": str(rows[-1][3]),
              "notes": dict(sorted(notes.items(), key=lambda kv: -kv[1])),
              "categories": dict(sorted(categories.items(), key=lambda kv: -kv[1])),
              "shares": {cat: round(n / len(fails), 4) for cat, n in categories.items()},
              "trace_check": check}
    print(json.dumps({k: result[k] for k in ("conversations", "failed", "categories", "trace_check")}, indent=1))
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
