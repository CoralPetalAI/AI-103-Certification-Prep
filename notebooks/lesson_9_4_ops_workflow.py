"""Lesson 9.4: retrieval as a fixed step of a workflow. Three steps, in the same order every time: retrieve the procedure from
the index, check its source, draft the answer with citations. When the check leaves no source, the question goes to a person,
and no answer is drafted.

Run it from the root of your fork, after `lesson_9_4_retrieval_tools.py index` has built the index l94-ops. Lab 9.4 in
Resources/ goes through it step by step:

    python notebooks/lesson_9_4_ops_workflow.py --save workflow_run.json

It reads three environment variables: SEARCH_ENDPOINT, SEARCH_QUERY_KEY (a query key is enough, because the workflow only
searches) and FOUNDRY_PROJECT_ENDPOINT.

Cost: one semantic query for each question, on the free plan, and one gpt-5.4-mini call for each drafted answer.
"""
import argparse
import asyncio
import json
import os
import time
from pathlib import Path

import requests
from agent_framework import Agent, Case, Default, WorkflowBuilder, WorkflowContext, executor
from agent_framework.foundry import FoundryChatClient
from azure.identity import DefaultAzureCredential

API = "api-version=2026-10-01"
INDEX = "l94-ops"
MIN_RERANKER = 2.0          # reranker score, 0 to 4 (Microsoft docs): below this a result doesn't count as a source
QUESTIONS = {"one_run": "baggage belt start up check emergency stop",     # labeled question RQ-36
             "no_source": "how do we test the cockpit voice recorder"}    # not in the maintenance library
STEPS = []                  # what each step did, for the saved run


def log(step, **what):
    STEPS.append({"step": step, "at": round(time.time() - STEPS[0]["t0"], 2) if STEPS else 0.0, **what})


# ---- step 1: retrieve (your code calls the index: no model decides whether to search)
@executor(id="retrieve")
async def retrieve(question: str, ctx: WorkflowContext[dict]) -> None:
    body = {"search": question, "queryType": "semantic", "semanticConfiguration": "l94-semantic", "top": 5,
            "select": "id,title,content,source_type,source_path"}
    r = requests.post(f"{os.environ['SEARCH_ENDPOINT'].rstrip('/')}/indexes/{INDEX}/docs/search?{API}",
                      headers={"api-key": os.environ["SEARCH_QUERY_KEY"]}, json=body, timeout=30)
    r.raise_for_status()
    hits = [{"id": h["id"], "title": h["title"], "source_type": h["source_type"], "source_path": h["source_path"],
             "reranker": round(h["@search.rerankerScore"], 2), "content": h["content"]} for h in r.json()["value"]]
    log("retrieve", results=[(h["id"], h["source_type"], h["reranker"]) for h in hits])
    await ctx.send_message({"question": question, "hits": hits})


# ---- step 2: check (keep only maintenance chunks with a source path and a reranker score of at least two)
@executor(id="check")
async def check(found: dict, ctx: WorkflowContext[dict]) -> None:
    kept = [h for h in found["hits"]
            if h["source_type"] == "maintenance" and h["source_path"] and h["reranker"] >= MIN_RERANKER]
    log("check", kept=[h["id"] for h in kept], dropped=[h["id"] for h in found["hits"] if h not in kept])
    await ctx.send_message({"question": found["question"], "sources": kept})


def has_source(msg: dict) -> bool:
    return bool(msg["sources"])


# ---- step 3: draft (the model writes only from the checked sources, and cites them)
def drafter():
    client = FoundryChatClient(project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], model="gpt-5.4-mini",
                               credential=DefaultAzureCredential())
    return Agent(client=client, name="mx-drafter", instructions=(
        "Answer the crew's question only from the sources given, in at most three sentences. After each sentence, "
        "cite the source id in square brackets, like [MX-041-1]."))


@executor(id="draft")
async def draft(checked: dict, ctx: WorkflowContext[None, dict]) -> None:
    sources = "\n\n".join(f"[{s['id']}] ({s['source_path']})\n{s['content']}" for s in checked["sources"])
    reply = await drafter().run(f"Question: {checked['question']}\n\nSources:\n{sources}")
    log("draft", answer=reply.text)
    await ctx.yield_output({"question": checked["question"], "answer": reply.text,
                            "sources": [s["source_path"] for s in checked["sources"]]})


@executor(id="to_person")
async def to_person(checked: dict, ctx: WorkflowContext[None, dict]) -> None:
    log("to_person", reason="no maintenance source passed the check")
    await ctx.yield_output({"question": checked["question"], "answer": None,
                            "handed_to_person": "No maintenance procedure found: a person answers this one."})


def build():
    return (WorkflowBuilder(start_executor=retrieve)
            .add_edge(retrieve, check)
            .add_switch_case_edge_group(check, [Case(condition=has_source, target=draft),
                                                Default(target=to_person)])
            .build())


async def run(question):
    STEPS.clear()
    STEPS.append({"step": "start", "t0": time.time()})
    result = await build().run(question)
    out = result.get_outputs()[0]
    steps = [{k: v for k, v in s.items() if k != "t0"} for s in STEPS]
    return {"question": question, "output": out, "steps": steps, "seconds": steps[-1]["at"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save")
    a = ap.parse_args()
    result = {name: asyncio.run(run(q)) for name, q in QUESTIONS.items()}
    for name, r in result.items():
        print(name, [s["step"] for s in r["steps"]], json.dumps(r["output"], ensure_ascii=False)[:400])
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n",
                                encoding="utf-8")


if __name__ == "__main__":
    main()
