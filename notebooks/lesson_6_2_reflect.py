"""Lesson 6.2: model reflection on Nexa Air's compensation questions: draft, critique and revise, graded answers and
graded reasoning steps, and when the extra tokens pay off.

Run it from the root of your fork, after `python generate_data.py`, with your lab set up as in Lab 4.1. Lab 6.2 in
Resources/ goes through it step by step:

    python notebooks/lesson_6_2_reflect.py run --save reflect_run.json
    python notebooks/lesson_6_2_reflect.py regrade reflect_run.json --save reflect_run_2.json
    python notebooks/lesson_6_2_reflect.py summary --question PQA-17 --save summary_run.json

QUESTIONS: the compensation questions of the policy test set (eval_policy_qa, the ones whose source is a
compensation page: UK261, EU261, or the Compensation and Goodwill Policy). Each question gets the page the test set
names, so the test measures reasoning on the page, not retrieval (that was Lesson 4.3's job).

For every question, four ways to answer:
  draft     one call, reasoning effort none: an answer and a decision record (RECORD)
  reflect   the draft, then CRITIQUE (the same model checks the draft against the page with a checklist) and, only if
            it finds a problem, a revision; at most MAX_ROUNDS critiques
  low       one call at reasoning effort low
  medium    one call at reasoning effort medium
Then a separate judge call grades every answer against the test set's reference answer (JUDGE), and a step judge
grades the three steps of the draft's and the reflected answer's decision records (STEPS). The judge is a model too:
graded twice, the same answer can come back right once and wrong once, so each distinct answer is graded once (when
the critique keeps the draft, the reflected answer IS the draft and shares its grade). Read its reasons, and check a
few by hand. `regrade` grades a saved run again without new answers. Save it into a second file, so that you can
compare the two gradings.

`summary` asks one question at reasoning effort medium with a reasoning summary, the supported way to see how a
reasoning model got there. Raw reasoning isn't returned.

You sign in with `az login`, no key in the code. The whole lab costs about 40 cents; the deployment's
tokens-per-minute limit sets the pace (the client waits and tries again when it hits the limit).
"""
import argparse
import html
import json
import os
import re
import sys
import time
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

DEPLOYMENT = "gpt-5.4-mini"
MAX_ROUNDS = 2
PAGES = ("passenger-rights-uk261", "passenger-rights-eu261", "compensation-goodwill-policy")
QUESTIONS = f"""
SELECT question_id, question, reference_answer, source_docs FROM eval_policy_qa
WHERE source_docs IN {PAGES} ORDER BY question_id"""

RECORD = {  # the answer and its decision record: three steps you can check
    "type": "object",
    "properties": {
        "answer": {"type": "string", "description": "the reply to the traveler, two or three sentences"},
        "rules": {"type": "string", "description": "which rule or policy applies to this flight, and why"},
        "facts": {"type": "string", "description": "the facts from the question and the page that decide it"},
        "outcome": {"type": "string", "description": "what the traveler gets: an amount, nothing, or another right"},
    },
    "required": ["answer", "rules", "facts", "outcome"], "additionalProperties": False,
}
VERDICT = {
    "type": "object",
    "properties": {"verdict": {"type": "string", "enum": ["keep", "revise"]},
                   "problems": {"type": "array", "items": {"type": "string"}}},
    "required": ["verdict", "problems"], "additionalProperties": False,
}
GRADE = {
    "type": "object",
    "properties": {"correct": {"type": "boolean"}, "issue": {"type": "string"}},
    "required": ["correct", "issue"], "additionalProperties": False,
}
STEP_GRADE = {
    "type": "object",
    "properties": {"rules_ok": {"type": "boolean"}, "facts_ok": {"type": "boolean"},
                   "outcome_ok": {"type": "boolean"}, "reason": {"type": "string"}},
    "required": ["rules_ok", "facts_ok", "outcome_ok", "reason"], "additionalProperties": False,
}

DRAFT = ("You answer Nexa Air travelers' questions using only the policy page below. Return the answer and its "
         "decision record: the rule that applies and why, the facts that decide it, and the outcome.\n\nPOLICY PAGE\n{page}")
CRITIQUE = ("You check a draft answer to a Nexa Air traveler's question against the policy page below. Check:\n"
            "1. Does the rule the draft applies cover this flight, given where it departs and who operates it?\n"
            "2. Are the delay, notice or other thresholds the page sets actually met?\n"
            "3. Does an exception on the page apply, such as extraordinary circumstances?\n"
            "4. Are any amount and currency exactly the page's?\n"
            "5. Does the answer say only what the page supports?\n"
            "Return keep if every check passes, otherwise revise with the problems you found.\n\nPOLICY PAGE\n{page}")
REVISE = ("You fix a draft answer to a Nexa Air traveler's question. Use only the policy page below. Fix exactly the "
          "problems listed, keep what was right, and return the answer and its decision record.\n\nPOLICY PAGE\n{page}")
JUDGE = ("You grade an answer to a Nexa Air policy question against the reference answer. The answer is correct if "
         "it agrees with every fact the reference states and contradicts none. Extra detail is fine unless it "
         "contradicts the reference. Give the wrong or missing fact as the issue, or an empty string.")
STEPS = ("You grade the three steps of a decision record against the policy page and the reference answer: rules "
         "(the right rule, applied for the right reason), facts (the facts that really decide it, read correctly) and "
         "outcome (what the traveler gets). Each is ok only if the page supports it.\n\nPOLICY PAGE\n{page}")


def client():
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    return project.get_openai_client().with_options(max_retries=8)


def page_text(doc):
    raw = Path("Datasets/documents/policy", f"{doc}.html").read_text(encoding="utf-8")
    raw = re.sub(r"<style.*?</style>", " ", raw, flags=re.S)
    raw = re.sub(r"</(p|h1|h2|h3|li|tr)>", "\n", raw)
    return html.unescape(re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", raw))).strip()


def questions():
    with connect() as con:
        return [dict(zip(("question_id", "question", "reference", "page"), r)) for r in con.sql(QUESTIONS).fetchall()]


def call(oc, instructions, text, schema, name, effort="none", **extra):
    start = time.perf_counter()
    r = oc.responses.create(model=DEPLOYMENT, instructions=instructions, input=text, reasoning={"effort": effort},
                            text={"format": {"type": "json_schema", "name": name, "strict": True, "schema": schema}},
                            **extra)
    u = r.usage
    return json.loads(r.output_text), {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                                       "reasoning_tokens": u.output_tokens_details.reasoning_tokens,
                                       "seconds": round(time.perf_counter() - start, 3)}


def add(total, usage):
    for k, v in usage.items():
        total[k] = round(total.get(k, 0) + v, 3)
    return total


def reflect(oc, q, page, draft, draft_usage):
    """Critique the draft; revise only when the critique finds a problem; stop after MAX_ROUNDS critiques."""
    answer, usage, rounds = draft, dict(draft_usage), []
    for _ in range(MAX_ROUNDS):
        text = f"QUESTION\n{q['question']}\n\nDRAFT\n{json.dumps(answer, ensure_ascii=False)}"
        verdict, u = call(oc, CRITIQUE.format(page=page), text, VERDICT, "critique")
        add(usage, u)
        rounds.append({"verdict": verdict["verdict"], "problems": verdict["problems"]})
        if verdict["verdict"] == "keep":
            break
        fix = text + "\n\nPROBLEMS\n" + "\n".join(f"- {p}" for p in verdict["problems"])
        answer, u = call(oc, REVISE.format(page=page), fix, RECORD, "answer")
        add(usage, u)
        rounds[-1]["revised"] = answer
    return answer, usage, rounds


def grade(oc, q, page, record, steps=False, cache=None):
    """Grade one answer (and, with steps, its decision record). The judge is a model too: the same answer can come
    back graded differently on a second call, so each distinct answer and record is graded once (cache)."""
    cache = {} if cache is None else cache
    key = record["answer"]
    if key not in cache:
        text = f"QUESTION\n{q['question']}\n\nREFERENCE ANSWER\n{q['reference']}\n\nANSWER\n{record['answer']}"
        g, _ = call(oc, JUDGE, text, GRADE, "grade", effort="low")
        cache[key] = {"correct": g["correct"], "issue": g["issue"]}
    out = dict(cache[key])
    if steps:
        steps_record = {k: record[k] for k in ("rules", "facts", "outcome")}
        skey = json.dumps(steps_record, ensure_ascii=False, sort_keys=True)
        if skey not in cache:
            s_text = (f"QUESTION\n{q['question']}\n\nREFERENCE ANSWER\n{q['reference']}\n\nDECISION RECORD\n"
                      f"{json.dumps(steps_record, ensure_ascii=False)}")
            cache[skey], _ = call(oc, STEPS.format(page=page), s_text, STEP_GRADE, "steps", effort="low")
        out["steps"] = cache[skey]
    return out


def run(oc):
    rows = []
    for q in questions():
        page = page_text(q["page"])
        draft, du = call(oc, DRAFT.format(page=page), q["question"], RECORD, "answer")
        final, ru, rounds = reflect(oc, q, page, draft, du)
        low, lu = call(oc, DRAFT.format(page=page), q["question"], RECORD, "answer", effort="low")
        medium, mu = call(oc, DRAFT.format(page=page), q["question"], RECORD, "answer", effort="medium")
        row = {"question_id": q["question_id"], "question": q["question"], "reference": q["reference"], "page": q["page"],
               "draft": {"record": draft, "usage": du}, "reflect": {"record": final, "usage": ru, "rounds": rounds},
               "low": {"record": low, "usage": lu}, "medium": {"record": medium, "usage": mu}}
        rows.append(grade_row(oc, row, page))
        print(q["question_id"], {k: rows[-1][k]["grade"]["correct"] for k in ("draft", "reflect", "low", "medium")},
              "rounds", len(rounds), flush=True)
    return {"deployment": DEPLOYMENT, "max_rounds": MAX_ROUNDS, "questions": rows, "summary": summarize(rows)}


def grade_row(oc, row, page):
    """Grade the four answers of one question: answers and the two decision records, each distinct one once."""
    q, cache = {"question": row["question"], "reference": row["reference"]}, {}
    for w in ("draft", "reflect", "low", "medium"):
        row[w]["grade"] = grade(oc, q, page, row[w]["record"], steps=w in ("draft", "reflect"), cache=cache)
    return row


def regrade(oc, path):
    """Grade a saved run again (no new answers): every distinct answer once. Use it to see how much the judge moves."""
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    for row in saved["questions"]:
        grade_row(oc, row, page_text(row["page"]))
        print(row["question_id"], {k: row[k]["grade"]["correct"] for k in ("draft", "reflect", "low", "medium")},
              flush=True)
    saved["summary"] = summarize(saved["questions"])
    return saved


def summarize(rows):
    ways = ("draft", "reflect", "low", "medium")
    tok = lambda r, w: r[w]["usage"]["input_tokens"] + r[w]["usage"]["output_tokens"]  # noqa: E731
    return {
        "questions": len(rows),
        "correct": {w: sum(r[w]["grade"]["correct"] for r in rows) for w in ways},
        "tokens": {w: sum(tok(r, w) for r in rows) for w in ways},
        "seconds": {w: round(sum(r[w]["usage"]["seconds"] for r in rows), 1) for w in ways},
        "flagged": sum(r["reflect"]["rounds"][0]["verdict"] == "revise" for r in rows),
        "revisions": sum(1 for r in rows for x in r["reflect"]["rounds"] if "revised" in x),
        "critiques": sum(len(r["reflect"]["rounds"]) for r in rows),
        "fixed": sum(not r["draft"]["grade"]["correct"] and r["reflect"]["grade"]["correct"] for r in rows),
        "broken": sum(r["draft"]["grade"]["correct"] and not r["reflect"]["grade"]["correct"] for r in rows),
        "steps": {w: {k: sum(r[w]["grade"]["steps"][k] for r in rows) for k in ("rules_ok", "facts_ok", "outcome_ok")}
                  for w in ("draft", "reflect")},
        "right_answer_wrong_step": {w: sum(r[w]["grade"]["correct"] and not all(
            r[w]["grade"]["steps"][k] for k in ("rules_ok", "facts_ok", "outcome_ok")) for r in rows)
            for w in ("draft", "reflect")},
    }


def summary(oc, question_id):
    q = next(x for x in questions() if x["question_id"] == question_id)
    start = time.perf_counter()
    r = oc.responses.create(model=DEPLOYMENT, instructions=DRAFT.format(page=page_text(q["page"])), input=q["question"],
                            reasoning={"effort": "medium", "summary": "auto"})
    summaries = [s.text for item in r.output if item.type == "reasoning" for s in (item.summary or [])]
    u = r.usage
    return {"deployment": DEPLOYMENT, "question_id": question_id, "question": q["question"], "reference": q["reference"],
            "answer": r.output_text, "reasoning_summary": summaries,
            "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
            "reasoning_tokens": u.output_tokens_details.reasoning_tokens,
            "seconds": round(time.perf_counter() - start, 3)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--save")
    s = sub.add_parser("summary")
    s.add_argument("--question", default="PQA-17")
    s.add_argument("--save")
    g = sub.add_parser("regrade")
    g.add_argument("path")
    g.add_argument("--save")
    a = ap.parse_args()
    oc = client()
    result = {"run": lambda: run(oc), "summary": lambda: summary(oc, a.question),
              "regrade": lambda: regrade(oc, a.path)}[a.cmd]()
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result.get("summary", result), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
