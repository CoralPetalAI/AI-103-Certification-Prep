"""Lesson 5.6: evaluate the disruption agent's behavior with Foundry's agent evaluators, in the cloud.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed, your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1), the vector store of Lab 5.2, the agent
version of Lab 5.3 (section 6), and the mock booking API running in another terminal (`python -m nexa_air_api`):

    python notebooks/lesson_5_6_evaluate_agent.py collect --limit 10 --save agent_eval.json
    python notebooks/lesson_5_6_evaluate_agent.py evaluate --save agent_eval.json
    cp agent_eval.json agent_eval.names-only.json
    python notebooks/lesson_5_6_evaluate_agent.py evidence --save agent_eval.json
    python notebooks/lesson_5_6_evaluate_agent.py evaluate --save agent_eval.json

collect sends the policy questions of the agent's test set (eval_disruption_cases, the cases that expect an answer
with a citation) to the agent's latest version, each in a new conversation, and keeps every reply with the tool calls
behind it. evaluate scores each conversation with three agent evaluators, with gpt-5.4-mini as the judge: intent
resolution (did it get what the traveler wanted), tool call accuracy (the right tools, with the right arguments) and
task adherence (did it follow its instructions). Each judgment comes back as pass or fail, with the judge's reason.

A judge can only check what it's shown. The first evaluation gives it the file names that the reply cites, not the
passages that the search returned. evidence fetches those passages from the stored responses, with no model call and
no new search, and the next evaluate shows them to the judge. The cp keeps the first scores.

The judge is a model, so its verdicts move: score a file a second time, on a copy, before you act on a small
difference. A verdict comes back empty when the judge hits your deployment's rate limit. The script waits 20 seconds
before each question. --limit takes the first questions; there are twenty. Keyless (Lesson 4.1). Cost: about 30 cents
on gpt-5.4-mini for the commands above, most of it for the judge, plus file search's own charges. It loads
agent_tools.py, lesson_5_2_policy_agent.py and lesson_5_3_tool_catalog.py, and Lesson 10.2's script loads this file, so
keep the names. Lab 5.6 in Resources/ walks you through it.
"""
import argparse
import importlib.util
import json
import os
import sys
import time
import warnings
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from openai import RateLimitError

HERE = Path(__file__).resolve().parent
for p in (HERE.parent / "Lesson 5.1", HERE.parent / "Lesson 5.2", HERE.parent / "Lesson 5.3"):
    sys.path.insert(0, str(p))
import agent_tools  # noqa: E402

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402


def _load(name, *files):
    path = next(p / f for p in (HERE, HERE.parent / "Lesson 5.2", HERE.parent / "Lesson 5.3") for f in files
                if (p / f).exists())
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


policy_agent = _load("policy_agent", "policy_agent.py", "lesson_5_2_policy_agent.py")
tool_catalog = _load("tool_catalog", "tool_catalog.py", "lesson_5_3_tool_catalog.py")
agent51 = policy_agent.agent51
AGENT_NAME = agent51.AGENT_NAME
JUDGE = "gpt-5.4-mini"
EVALUATORS = ["intent_resolution", "tool_call_accuracy", "task_adherence"]
PACE_SECONDS = 20  # about 7,000 tokens a question: at most 21,000 a minute, and the lab's mini allows 50,000
warnings.filterwarnings("ignore", message="The Evals API is deprecated", category=DeprecationWarning)


def policy_cases(limit=None):
    """The test set's policy questions: one traveler message each, answered from the policies with a citation."""
    rows = connect().execute("""SELECT case_id, turns_json, expected_tools FROM eval_disruption_cases
                                WHERE expected_outcome = 'answer with citation' ORDER BY case_id""").fetchall()
    cases = [{"case_id": c, "question": json.loads(t)[0]["content"], "expected_tools": e.split(";")}
             for c, t, e in rows]
    return cases[:limit] if limit else cases


def run_turn(openai, conversation_id, text, api_tools, identity, api):
    """Lesson 5.2's turn loop, plus Lesson 5.3's local_time, which runs here in our code."""
    real = agent_tools.call

    def call(tools, name, args, who, api_=None, **kw):
        if name == "local_time":
            return 200, tool_catalog.local_time(**args)
        return real(tools, name, args, who, api_, **kw)

    agent_tools.call = call
    try:
        return policy_agent.run_turn(openai, conversation_id, text, api_tools, identity, api)
    finally:
        agent_tools.call = real


def collect(project, api, limit):
    latest = next(iter(project.agents.list_versions(agent_name=AGENT_NAME)))  # newest first
    definition = latest.definition
    api_tools, schemas = agent51.tools(api)
    identity = f"{latest.name}:{latest.version}"
    out = []
    with project.get_openai_client(agent_name=latest.name) as client:
        openai = client.with_options(max_retries=10)  # a 429 waits for Retry-After, then retries
        for case in policy_cases(limit):
            for attempt in range(10):  # the deployment is shared: on a rate limit, wait and start the case over
                try:
                    time.sleep(PACE_SECONDS)
                    conv = openai.conversations.create(metadata={"channel": "test set", "lesson": "5.6",
                                                                 "case": case["case_id"]})
                    turn = run_turn(openai, conv.id, case["question"], api_tools, identity, api)
                    break
                except RateLimitError:
                    if attempt == 9:
                        raise
                    time.sleep(60)
            out.append({**case, "conversation_id": conv.id, "restarts": attempt, **turn})
            used = [c["function"] for c in turn["calls"]] + ["file_search"] * len(turn["file_searches"])
            print(f"{case['case_id']}: {used} {len(turn['citations'])} citations")
    tools = [t.as_dict() if hasattr(t, "as_dict") else dict(t) for t in definition.tools]
    return {"agent": {"name": latest.name, "version": latest.version, "model": definition.model},
            "instructions": definition.instructions, "tools": tools, "cases": out}


def evidence(project, saved):
    """The passages each file search returned, read back from the stored responses: every file_search_call in the
    conversation names the response that made it, and retrieving that response with include=file_search_call.results
    returns the search's results (file, score, text). No model call and no new search."""
    with project.get_openai_client(agent_name=saved["agent"]["name"]) as openai:
        for case in saved["cases"]:
            found = []
            for it in openai.conversations.items.list(case["conversation_id"], order="asc"):
                if it.type != "file_search_call":
                    continue
                rid = it.to_dict()["created_by"]["response_id"]
                r = openai.responses.retrieve(rid, include=["file_search_call.results"])
                call = next(o for o in r.output if o.type == "file_search_call" and o.id == it.id)
                found.append([{"filename": x.filename, "score": round(x.score, 4), "text": x.text}
                              for x in call.results or []])
            assert len(found) == len(case["file_searches"]), case["case_id"]
            for s, results in zip(case["file_searches"], found):
                s["results"] = results
            print(f"{case['case_id']}: {[len(x) for x in found]} passages")
    return saved


def tool_definitions(saved):
    """The agent's tools as the evaluators expect them: name, description, JSON Schema parameters."""
    defs = []
    for t in saved["tools"]:
        if t.get("type") == "function":
            defs.append({"name": t["name"], "description": t.get("description", ""), "parameters": t["parameters"]})
        elif t.get("type") == "file_search":
            defs.append({"name": "file_search", "description": "Search Nexa Air's policy library (vector store)",
                         "parameters": {"type": "object", "properties": {"queries": {"type": "array",
                                                                                     "items": {"type": "string"}}}}})
    return defs


def item(saved, case):
    """One conversation in the evaluators' message format: the system message and the traveler's question, then
    the agent's tool calls, their results and its reply."""
    query = [{"role": "system", "content": saved["instructions"]},
             {"role": "user", "content": [{"type": "text", "text": case["question"]}]}]
    response, n = [], 0
    for s in case["file_searches"]:
        n += 1
        if "results" in s:  # after `evidence`: the passages the search returned
            result = {"status": s["status"], "results": [{"file": x["filename"], "text": x["text"]}
                                                         for x in s["results"]]}
        else:  # the first evaluation: only the files the reply cites
            result = {"status": s["status"], "cited_files": sorted({c["filename"] for c in case["citations"]})}
        response += [{"role": "assistant", "content": [{"type": "tool_call", "tool_call_id": f"call_{n}",
                                                        "name": "file_search",
                                                        "arguments": {"queries": s["queries"]}}]},
                     {"role": "tool", "tool_call_id": f"call_{n}",
                      "content": [{"type": "tool_result", "tool_result": result}]}]
    for c in case["calls"]:
        n += 1
        response += [{"role": "assistant", "content": [{"type": "tool_call", "tool_call_id": f"call_{n}",
                                                        "name": c["function"], "arguments": c["arguments"]}]},
                     {"role": "tool", "tool_call_id": f"call_{n}",
                      "content": [{"type": "tool_result", "tool_result": c["result"]}]}]
    response.append({"role": "assistant", "content": [{"type": "text", "text": case["reply"]}]})
    return {"case_id": case["case_id"], "query": query, "response": response,
            "tool_definitions": tool_definitions(saved)}


def evaluate(project, saved):
    from azure.ai.projects.models import TestingCriterionAzureAIEvaluator as C
    from openai.types.eval_create_params import DataSourceConfigCustom
    mapping = {"intent_resolution": {"query": "{{item.query}}", "response": "{{item.response}}",
                                     "tool_definitions": "{{item.tool_definitions}}"},
               "tool_call_accuracy": {"query": "{{item.query}}", "response": "{{item.response}}",
                                      "tool_definitions": "{{item.tool_definitions}}"},
               "task_adherence": {"query": "{{item.query}}", "response": "{{item.response}}",
                                  "tool_definitions": "{{item.tool_definitions}}"}}
    criteria = [C(type="azure_ai_evaluator", name=n, evaluator_name=f"builtin.{n}",
                  initialization_parameters={"model": JUDGE}, data_mapping=mapping[n]) for n in EVALUATORS]
    items = [item(saved, c) for c in saved["cases"]]
    client = project.get_openai_client()
    ev = client.evals.create(name="lesson-5-6-agent-behavior", testing_criteria=criteria,
                             data_source_config=DataSourceConfigCustom(type="custom", item_schema={
                                 "type": "object", "properties": {"case_id": {"type": "string"},
                                                                  "query": {"type": "array"},
                                                                  "response": {"type": "array"},
                                                                  "tool_definitions": {"type": "array"}},
                                 "required": ["case_id", "query", "response", "tool_definitions"]}))
    run = client.evals.runs.create(eval_id=ev.id, name="lesson-5-6-agent-behavior-run", data_source={
        "type": "jsonl", "source": {"type": "file_content", "content": [{"item": it} for it in items]}})
    print(f"eval {ev.id}, run {run.id}", file=sys.stderr)
    while run.status not in ("completed", "failed", "canceled"):
        time.sleep(20)
        run = client.evals.runs.retrieve(run_id=run.id, eval_id=ev.id)
    if run.status != "completed":
        raise RuntimeError(f"evaluation run ended {run.status}: {run.error}")
    outputs = [o.to_dict() for o in client.evals.runs.output_items.list(run_id=run.id, eval_id=ev.id)]
    by_case = {c["case_id"]: c for c in saved["cases"]}  # questions repeat in the test set: match on the case id
    for o in outputs:
        by_case[(o.get("datasource_item") or {})["case_id"]]["results"] = {r["name"]: {k: r.get(k) for k in ("score", "label", "passed", "threshold",
                                                                         "reason")} for r in o.get("results", [])}
    summary = {}
    for n in EVALUATORS:
        res = [c["results"].get(n, {}) for c in saved["cases"] if "results" in c]
        summary[n] = {"scored": sum(r.get("passed") is not None for r in res),
                      "passed": sum(r.get("passed") is True for r in res),
                      "failed": sum(r.get("passed") is False for r in res)}
    failures = [{"case_id": c["case_id"], "evaluator": n, "question": c["question"], "reply": c["reply"],
                 **c["results"][n]} for c in saved["cases"] for n in EVALUATORS
                if c.get("results", {}).get(n, {}).get("passed") is False]
    return {"eval_id": ev.id, "run_id": run.id, "judge": JUDGE, "summary": summary, "failures": failures,
            "run": {k: v for k, v in run.to_dict().items() if k in ("status", "result_counts", "per_testing_criteria_results")}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["collect", "evidence", "evaluate"])
    ap.add_argument("--api", default=agent_tools.API)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--save", required=True)
    a = ap.parse_args()
    path = Path(a.save)
    with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                          credential=cred) as project:
        if a.command == "collect":
            saved = collect(project, a.api, a.limit)
        elif a.command == "evidence":
            saved = evidence(project, json.loads(path.read_text(encoding="utf-8")))
        else:
            saved = json.loads(path.read_text(encoding="utf-8"))
            saved["evaluation"] = evaluate(project, saved)
            print(json.dumps(saved["evaluation"]["summary"], indent=1))
    path.write_text(json.dumps(saved, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
