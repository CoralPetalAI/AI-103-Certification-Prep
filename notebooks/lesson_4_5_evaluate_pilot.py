"""Lesson 4.5: evaluate the 2026 policy search pilot's answers with Foundry evaluators, in the cloud.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed and your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1):

    python notebooks/lesson_4_5_evaluate_pilot.py quality --save pilot_quality.json
    python notebooks/lesson_4_5_evaluate_pilot.py safety --limit 20 --save pilot_safety.json
    # a run that's still going (or one you started earlier): wait for it and read it, without paying again
    python notebooks/lesson_4_5_evaluate_pilot.py quality --fetch <eval_id> <run_id> --save pilot_quality.json

The pilot gave 3,000 answers (policy_search_pilot), but advisors asked the same questions again and again: there are
far fewer distinct question, answer and cited-page triples. Each distinct triple is evaluated once, and its result
counts for every row that repeats it, so the bill follows the distinct answers, not the rows. quality runs two
AI-assisted evaluators with your own deployment as the judge: groundedness (is the answer supported by the page it
cites? the page's text is the context) and relevance (does it answer the question?). safety runs two risk and
safety evaluators (violence, hate and unfairness) on a small sample: Microsoft's hosted safety models score them,
billed by use. Results also appear in your project's Evaluations page. Keyless (Lesson 4.1). Each new run prints its
eval and run IDs first, so a run you stop waiting for can be read later with --fetch.

The evaluation calls go through your project's OpenAI-compatible client (project.get_openai_client(), the evals
methods), as Microsoft Learn's Foundry cloud-evaluation pages show. The openai package marks those methods deprecated
because OpenAI scheduled its OWN hosted Evals service to shut down on 30 November 2026; your calls go to Foundry's
evaluation service in your project, which Microsoft runs (its /openai/v1/evals route is generally available), so the
script silences that one warning. Lab 4.5 in Resources/ walks you through it.
"""
import argparse
import importlib.util
import json
import os
import sys
import time
import warnings
from collections import Counter
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("rag_app", _here.parent / "Lesson 4.3" / "rag_app.py")
if not Path(_spec.origin).exists():  # in the public repo both scripts sit side by side in notebooks/
    _spec = importlib.util.spec_from_file_location("rag_app", _here / "lesson_4_3_rag_app.py")
rag_app = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rag_app)

JUDGE = "gpt-5.4-mini"
warnings.filterwarnings("ignore", message="The Evals API is deprecated", category=DeprecationWarning)
COMPENSATION = {"passenger-rights-eu261", "passenger-rights-uk261", "compensation-goodwill-policy"}


def pilot_items():
    """The pilot's distinct (question, answer, cited page) triples, with how many rows repeat each."""
    with connect() as con:
        rows = con.sql("SELECT question, answer, cited_doc FROM policy_search_pilot").fetchall()
    pages = {}
    for c in rag_app.load_library():
        pages.setdefault(c["doc"], []).append(c["content"])
    counts = Counter(rows)
    return [{"query": q, "response": a, "context": "\n\n".join(pages[d]), "cited_doc": d, "rows": n}
            for (q, a, d), n in sorted(counts.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1]))], len(rows)


def criteria(kind):
    from azure.ai.projects.models import TestingCriterionAzureAIEvaluator as C
    if kind == "quality":
        return [C(type="azure_ai_evaluator", name="groundedness", evaluator_name="builtin.groundedness",
                  initialization_parameters={"model": JUDGE},
                  data_mapping={"query": "{{item.query}}", "response": "{{item.response}}", "context": "{{item.context}}"}),
                C(type="azure_ai_evaluator", name="relevance", evaluator_name="builtin.relevance",
                  initialization_parameters={"model": JUDGE},
                  data_mapping={"query": "{{item.query}}", "response": "{{item.response}}"})]
    return [C(type="azure_ai_evaluator", name=n, evaluator_name=f"builtin.{n}",
              data_mapping={"query": "{{item.query}}", "response": "{{item.response}}"})
            for n in ("violence", "hate_unfairness")]


def evaluate(items, kind, name, fetch=None):
    """Create an evaluation and run it on the items, or (fetch = (eval_id, run_id)) read a run made earlier."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential
    from openai.types.eval_create_params import DataSourceConfigCustom
    fields = ["query", "response", "context"] if kind == "quality" else ["query", "response"]
    with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                          credential=cred) as project:
        client = project.get_openai_client()
        if fetch:
            eval_id, run_id = fetch
            run = client.evals.runs.retrieve(run_id=run_id, eval_id=eval_id)
        else:
            ev = client.evals.create(
                name=name, testing_criteria=criteria(kind),
                data_source_config=DataSourceConfigCustom(type="custom", item_schema={
                    "type": "object", "properties": {f: {"type": "string"} for f in fields}, "required": fields}))
            run = client.evals.runs.create(eval_id=ev.id, name=f"{name}-run", data_source={
                "type": "jsonl", "source": {"type": "file_content",
                                            "content": [{"item": {f: it[f] for f in fields}} for it in items]}})
            eval_id = ev.id
            print(f"eval {eval_id}, run {run.id}: read it later with --fetch {eval_id} {run.id}", file=sys.stderr)
        while run.status not in ("completed", "failed", "canceled"):
            time.sleep(60 if fetch else 15)
            run = client.evals.runs.retrieve(run_id=run.id, eval_id=eval_id)
        if run.status != "completed":
            raise RuntimeError(f"evaluation run ended {run.status}: {run.error}")
        out = list(client.evals.runs.output_items.list(run_id=run.id, eval_id=eval_id))
        return run.to_dict(), [o.to_dict() for o in out]


def merge(items, outputs):
    """Match each output to its item by the query and response it scored."""
    by_key = {(it["query"], it["response"]): it for it in items}
    for o in outputs:
        item = o.get("datasource_item") or {}
        it = by_key[(item.get("query"), item.get("response"))]
        it["results"] = {r["name"]: {k: r.get(k) for k in ("score", "label", "passed", "threshold", "reason")}
                         for r in o.get("results", [])}
    return items


def summarize(items, total_rows):
    s = {"rows": total_rows, "distinct": len(items)}
    for name in sorted({n for it in items for n in it.get("results", {})}):
        failed = [it for it in items if it["results"].get(name, {}).get("passed") is False]
        scored = [it for it in items if it["results"].get(name, {}).get("passed") is not None]
        s[name] = {"distinct_scored": len(scored), "distinct_failed": len(failed),
                   "rows_failed": sum(it["rows"] for it in failed),
                   "rows_failed_compensation": sum(it["rows"] for it in failed if it["cited_doc"] in COMPENSATION)}
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("kind", choices=["quality", "safety"])
    ap.add_argument("--limit", type=int, help="evaluate only the first N distinct answers")
    ap.add_argument("--fetch", nargs=2, metavar=("EVAL_ID", "RUN_ID"),
                    help="read an evaluation run made earlier (same kind and --limit) instead of starting one")
    ap.add_argument("--save")
    a = ap.parse_args()
    items, total = pilot_items()
    if a.limit:
        items = items[:a.limit]
        total = sum(it["rows"] for it in items)
    run, outputs = evaluate(items, a.kind, f"policy-pilot-{a.kind}", a.fetch)
    items = merge(items, outputs)
    summary = summarize(items, total)
    print(json.dumps(summary, indent=1))
    if a.save:
        keep = {k: run.get(k) for k in ("id", "eval_id", "status", "result_counts", "per_testing_criteria_results",
                                         "per_model_usage", "created_at")}
        keep["last_result_at"] = max((o.get("created_at") or 0 for o in outputs), default=None)
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump({"kind": a.kind, "judge": JUDGE if a.kind == "quality" else None, "run": keep,
                       "summary": summary, "items": [{k: v for k, v in it.items() if k != "context"} for it in items]},
                      f, indent=1, ensure_ascii=False, default=str)
            f.write("\n")


if __name__ == "__main__":
    main()
