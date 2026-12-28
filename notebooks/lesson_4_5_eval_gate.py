"""Lesson 4.5: an evaluation gate. Exit code 0 lets the pipeline continue; exit code 1 stops it.

    # on a saved evaluation run (no new evaluation)
    python notebooks/lesson_4_5_eval_gate.py --results pilot_quality.json --threshold 0.9
    # evaluate the Lesson 4.3 app's test-set answers first, then decide
    python notebooks/lesson_4_5_eval_gate.py --answers rag_test_set.json --threshold 0.9

The gate has three rules:
1. The share of test cases that pass groundedness is at least --threshold. Pass rate = passed test cases / all test
   cases, each distinct case counted once (as Microsoft's own pass-rate gates count them).
2. No question the library can't answer got an answer. None is allowed: that answer is a guess.
3. Of the questions the library can answer, the app refused at most --max-refused (one in ten). Some are allowed,
   because a refusal offers the traveler a person. Without this rule, an app that refuses almost everything can pass.

Rules 2 and 3 need a test set that says which questions have an answer, so they apply to --answers. --answers runs a
cloud evaluation on your own judge deployment first (lesson_4_5_evaluate_pilot.py does the work); the context for
each answer is the text of the chunks the app retrieved. Lab 4.5 in Resources/ walks you through it.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("evaluate_pilot", _here / "evaluate_pilot.py")
if not Path(_spec.origin).exists():
    _spec = importlib.util.spec_from_file_location("evaluate_pilot", _here / "lesson_4_5_evaluate_pilot.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)


def from_results(path):
    run = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = [it for it in run["items"] if "groundedness" in it.get("results", {})]
    passed = sum(it["results"]["groundedness"]["passed"] is True for it in cases)
    return {"cases": len(cases), "passed": passed}


def from_answers(path):
    app = json.loads(Path(path).read_text(encoding="utf-8"))
    chunks = {c["id"]: c["content"] for c in ev.rag_app.load_library()}
    answered = [r for r in app["results"] if r["answerable"]]
    items = [{"query": r["question"], "response": r["answer"], "rows": 1, "cited_doc": ",".join(r["cited_docs"]),
              "context": "\n\n".join(chunks[i] for i in r["retrieved"])} for r in answered]
    if items:  # an app that refused every question leaves nothing to judge
        _, outputs = ev.evaluate(items, "quality", "policy-app-gate")
        items = ev.merge(items, outputs)
    passed = sum(it["results"]["groundedness"]["passed"] is True for it in items)
    # answerable = the app gave an answer; truth_answerable = the library has one
    has_answer = [r for r in app["results"] if r["truth_answerable"]]
    no_answer = [r for r in app["results"] if not r["truth_answerable"]]
    return {"cases": len(items), "passed": passed,
            "unanswerable": len(no_answer), "answered_unanswerable": sum(r["answerable"] for r in no_answer),
            "answerable": len(has_answer), "refused_answerable": sum(not r["answerable"] for r in has_answer)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--answers", help="the app's saved test-set run (lesson_4_3_rag_app.py test-set --save)")
    src.add_argument("--results", help="a saved evaluation run (lesson_4_5_evaluate_pilot.py quality --save)")
    ap.add_argument("--threshold", type=float, default=0.9, help="the lowest groundedness pass rate allowed")
    ap.add_argument("--max-refused", type=float, default=0.1, help="the highest share of answerable questions refused")
    ap.add_argument("--save")
    a = ap.parse_args()
    r = from_answers(a.answers) if a.answers else from_results(a.results)
    r["pass_rate"], r["threshold"] = round(r["passed"] / max(r["cases"], 1), 4), a.threshold
    rules = [r["pass_rate"] >= a.threshold]
    print(f"groundedness: {r['passed']} of {r['cases']} test cases pass ({r['pass_rate']:.1%}); threshold {a.threshold:.0%}")
    if a.answers:
        r["refused_share"], r["max_refused"] = round(r["refused_answerable"] / r["answerable"], 4), a.max_refused
        rules += [r["answered_unanswerable"] == 0, r["refused_share"] <= a.max_refused]
        print(f"unanswerable questions answered: {r['answered_unanswerable']} of {r['unanswerable']}; none allowed")
        print(f"answerable questions refused: {r['refused_answerable']} of {r['answerable']} "
              f"({r['refused_share']:.1%}); at most {a.max_refused:.0%}")
    else:
        print("refusals: not counted (no test set says which questions have an answer)")
    r["gate"] = "pass" if all(rules) else "fail"
    print(f"gate: {r['gate']}")
    if a.save:
        Path(a.save).write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")
    sys.exit(0 if r["gate"] == "pass" else 1)


if __name__ == "__main__":
    main()
