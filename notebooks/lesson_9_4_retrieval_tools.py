"""Lesson 9.4: connect Nexa Air's search index to agents, two ways, and ask both the same five questions.

First the Azure AI Search tool, which lets an agent query one index with a query type, a filter and a result count that
you set. Then a Foundry IQ knowledge source and knowledge base over the same index, reached through the knowledge base's
MCP endpoint and its one tool, `knowledge_base_retrieve`.

Run it from the root of your fork, after Lessons 9.1 and 9.3. Lab 9.4 in Resources/ goes through it step by step, with
the two project connections in between:

    python notebooks/lesson_9_4_retrieval_tools.py index --save tool_run.json      # l94-ops, the agents' index
    python notebooks/lesson_9_4_retrieval_tools.py tool --save tool_run.json       # needs connection 1, l94-search
    python notebooks/lesson_9_4_retrieval_tools.py kb                              # knowledge source, knowledge base
    python notebooks/lesson_9_4_retrieval_tools.py retrieve --save kb_run.json     # one call, no agent
    python notebooks/lesson_9_4_retrieval_tools.py kb-agent --save kb_run.json     # needs connection 2, l94-kb-mcp
    python notebooks/lesson_9_4_retrieval_tools.py cleanup                         # agents, base, source, index

It reads these environment variables: SEARCH_ENDPOINT and SEARCH_ADMIN_KEY (the search service with the index of Lesson
9.1; Free is enough), CHUNKS_ENDPOINT and CHUNKS_KEY (the service with the chunks of Lesson 9.3, for `index` only; without
them it looks for the chunks on the first service), FOUNDRY_PROJECT_ENDPOINT, and SEARCH_QUERY_KEY for `retrieve`, if set.

The agents' index, `l94-ops`: the maintenance chunks of Lesson 9.3 (the text of the scanned pages included), plus the
policy pages, photos, calls and clips of the Lesson 9.1 index, each with its source type and path. It's text only: a Free
service has no identity to call an embedding model, so the tool uses the semantic query type (keyword search, then the
semantic ranker). A vector query type needs vectors and a vectorizer in the index.

Cost: the agents run on gpt-5.4-mini, a few cents of tokens. The knowledge base uses minimal reasoning effort and extractive
output, so retrieval calls no model, and the semantic ranker runs on its free plan.
"""
import argparse
import csv
import json
import os
import re
import time
from pathlib import Path

import requests

API = "api-version=2026-10-01"
PREVIEW = "api-version=2026-11-01-preview"   # baseFilter on a knowledge source; the knowledge base MCP endpoint
INDEX, SEMANTIC = "l94-ops", "l94-semantic"
KS, KB = "l94-ops-ks", "l94-ops-kb"
TOOL_AGENT, KB_AGENT = "l94-mx-search-agent", "l94-mx-kb-agent"
SEARCH_CONNECTION, KB_CONNECTION = "l94-search", "l94-kb-mcp"
MAINTENANCE = "source_type eq 'maintenance'"
LABELS = Path("Datasets/search_relevance_labels.csv")
INSTRUCTIONS = ("You answer Nexa Air ground and cabin crews' questions about equipment checks. Use your search tool "
                "for every question and answer only from what it returns, in at most three sentences. Cite every "
                "document you use. If the results don't answer the question, say you don't know.")


def base(endpoint=None):
    return (endpoint or os.environ["SEARCH_ENDPOINT"]).rstrip("/")


def call(method, path, body=None, ok=(200, 201, 204), endpoint=None, key=None, api=API):
    r = requests.request(method, f"{base(endpoint)}{path}{'&' if '?' in path else '?'}{api}",
                         headers={"api-key": key or os.environ["SEARCH_ADMIN_KEY"],
                                  "Content-Type": "application/json"}, json=body)
    if r.status_code not in ok:
        raise SystemExit(f"{method} {path}: {r.status_code} {r.text[:600]}")
    return r.json() if r.content else {}


# ---- the index the agents read
INDEX_DEF = {
    "name": INDEX,
    "fields": [
        {"name": "id", "type": "Edm.String", "key": True, "filterable": True},
        {"name": "title", "type": "Edm.String", "searchable": True, "filterable": True},
        {"name": "content", "type": "Edm.String", "searchable": True, "analyzer": "en.microsoft"},
        {"name": "source_type", "type": "Edm.String", "filterable": True, "facetable": True},
        {"name": "source_path", "type": "Edm.String", "filterable": True},
        {"name": "url", "type": "Edm.String"},                          # what a citation links to
        {"name": "equipment", "type": "Collection(Edm.String)", "filterable": True, "facetable": True},
    ],
    "semantic": {"defaultConfiguration": SEMANTIC, "configurations": [{
        "name": SEMANTIC, "prioritizedFields": {"titleField": {"fieldName": "title"},
                                                "prioritizedContentFields": [{"fieldName": "content"}]}}]},
}


def all_docs(index, select, endpoint=None, key=None, flt=None):
    docs, skip = [], 0
    while True:
        body = {"search": "*", "select": select, "top": 1000, "skip": skip, "orderby": None}
        if flt:
            body["filter"] = flt
        page = call("POST", f"/indexes/{index}/docs/search", body, endpoint=endpoint, key=key)["value"]
        docs += page
        skip += len(page)
        if len(page) < 1000:
            return docs


def index(args):
    """One search document per maintenance chunk (Lesson 9.3) and per other source (Lesson 9.1)."""
    chunks = all_docs("nexa-mx-chunks", "chunk_id,title,chunk,equipment",
                      endpoint=os.environ.get("CHUNKS_ENDPOINT"), key=os.environ.get("CHUNKS_KEY"))
    by_doc = {}
    for c in chunks:
        by_doc.setdefault(c["title"], []).append(c)
    docs = []
    for title, parts in sorted(by_doc.items()):
        parts.sort(key=lambda c: int(re.search(r"(\d+)$", c["chunk_id"]).group(1)))
        for n, c in enumerate(parts, 1):
            path = f"Datasets/documents/maintenance/{title}"
            docs.append({"id": f"{Path(title).stem}-{n}", "title": title, "content": c["chunk"],
                         "source_type": "maintenance", "source_path": path, "url": path,
                         "equipment": c.get("equipment") or []})
    other = all_docs("nexa-ops", "id,title,content,source_type,source_path", flt="source_type ne 'maintenance'")
    for d in other:
        docs.append({"id": d["id"], "title": d["title"], "content": d["content"], "source_type": d["source_type"],
                     "source_path": d["source_path"], "url": d["source_path"], "equipment": []})
    call("PUT", f"/indexes/{INDEX}", INDEX_DEF)
    for i in range(0, len(docs), 100):
        out = call("POST", f"/indexes/{INDEX}/docs/index",
                   {"value": [{"@search.action": "mergeOrUpload", **d} for d in docs[i:i + 100]]})
        assert all(v["status"] for v in out["value"]), out
    kinds = {}
    for d in docs:
        kinds[d["source_type"]] = kinds.get(d["source_type"], 0) + 1
    print(f"{INDEX}: {len(docs)} documents {kinds}")
    save(args, {"index": {"name": INDEX, "documents": len(docs), "by_kind": kinds,
                          "maintenance_docs": len(by_doc), "semantic": SEMANTIC,
                          "fields": [f["name"] for f in INDEX_DEF["fields"]]}})


# ---- the five questions: every tenth labeled question
def questions():
    rows = list(csv.DictReader(LABELS.open(encoding="utf-8")))
    qs = {}
    for r in rows:
        q = qs.setdefault(r["query_id"], {"id": r["query_id"], "question": r["query"], "labeled": {}})
        q["labeled"][r["doc_id"]] = int(r["grade"])
    ids = sorted(qs)
    return [qs[i] for i in ids[9::10]]


def doc_of(text):
    """MX-041.pdf, MX-041-2, a source path: the maintenance document it names, or the text itself."""
    m = re.search(r"MX-\d{3}", text or "")
    return m.group(0) if m else (text or "")


def answer_of(response):
    out = {"answer": response.output_text, "cited": [], "calls": []}
    for item in response.output:
        if item.type == "message":
            for part in item.content:
                for a in getattr(part, "annotations", None) or []:
                    if a.type == "url_citation":
                        out["cited"].append({"title": getattr(a, "title", None), "url": a.url})
        elif item.type != "reasoning":
            out["calls"].append(item.type)
    return out


def score(q, out):
    cited = sorted({doc_of(c["title"] or "") or doc_of(c["url"]) for c in out["cited"]})
    best = [d for d, g in q["labeled"].items() if g == 3]
    return {**out, "cited_docs": cited, "best": best, "best_cited": any(b in cited for b in best),
            "labeled_cited": sorted(d for d in cited if d in q["labeled"])}


def ask_all(project, agent_name, label):
    runs = []
    with project.get_openai_client(agent_name=agent_name) as client:
        openai = client.with_options(max_retries=10)
        for q in questions():
            t0 = time.time()
            r = openai.responses.create(input=q["question"], tool_choice="required")
            run = score(q, answer_of(r))
            runs.append({"id": q["id"], "question": q["question"], "seconds": round(time.time() - t0, 2),
                         "tokens": r.usage.total_tokens, **run})
            print(f"{label} {q['id']}: cited {run['cited_docs']} best {run['best']} ({runs[-1]['seconds']} s)")
    return runs


def project_client():
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential
    return AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())


# ---- 1. the index as an agent tool
def search_tool(connection_id):
    from azure.ai.projects.models import (AISearchIndexResource, AzureAISearchQueryType, AzureAISearchTool,
                                          AzureAISearchToolResource)
    return AzureAISearchTool(azure_ai_search=AzureAISearchToolResource(indexes=[AISearchIndexResource(
        project_connection_id=connection_id,
        index_name=INDEX,
        query_type=AzureAISearchQueryType.SEMANTIC,   # keyword, then the semantic ranker (no vectorizer on Free)
        top_k=5,                                      # results the model reads per search
        filter=MAINTENANCE,                           # every search: maintenance chunks only
    )]))


def tool(args):
    from azure.ai.projects.models import PromptAgentDefinition
    with project_client() as project:
        conn = project.connections.get(SEARCH_CONNECTION)
        agent = project.agents.create_version(agent_name=TOOL_AGENT, definition=PromptAgentDefinition(
            model=args.deployment, instructions=INSTRUCTIONS, tools=[search_tool(conn.id)]))
        runs = ask_all(project, agent.name, "tool")
    result = {"agent": {"name": agent.name, "version": agent.version, "model": args.deployment},
              "tool": {"index": INDEX, "query_type": "semantic", "top_k": 5, "filter": MAINTENANCE},
              "runs": runs}
    save(args, result)


# ---- 2. a Foundry IQ knowledge source and knowledge base over the same index
KNOWLEDGE_SOURCE = {
    "name": KS, "kind": "searchIndex",
    "description": "Nexa Air maintenance and ground-equipment procedures, one chunk per search document.",
    "searchIndexParameters": {
        "searchIndexName": INDEX,
        "semanticConfigurationName": SEMANTIC,
        "searchFields": [{"name": "title"}, {"name": "content"}],
        "sourceDataFields": [{"name": "title"}, {"name": "source_path"}, {"name": "source_type"}],
        "baseFilter": MAINTENANCE,                    # the same filter as the tool, stored on the source
    },
}
KNOWLEDGE_BASE = {
    "name": KB,
    "knowledgeSources": [{"name": KS}],
    "retrievalReasoningEffort": {"kind": "minimal"},  # no query planning model
    "outputMode": "extractiveData",                   # grounding chunks back, no synthesized answer
}


def kb(_):
    call("PUT", f"/knowledgesources/{KS}", KNOWLEDGE_SOURCE, api=PREVIEW)
    call("PUT", f"/knowledgebases/{KB}", KNOWLEDGE_BASE, api=PREVIEW)
    print(f"knowledge source {KS} on {INDEX}; knowledge base {KB}: minimal effort, extractive data")


def retrieve_once(question, key=None):
    body = {"intents": [{"type": "semantic", "search": question}],
            "retrievalReasoningEffort": {"kind": "minimal"}, "outputMode": "extractiveData",
            "includeActivity": True, "maxOutputDocuments": 5,
            "knowledgeSourceParams": [{"knowledgeSourceName": KS, "kind": "searchIndex", "includeReferences": True,
                                       "includeReferenceSourceData": True}]}
    t0 = time.time()
    out = call("POST", f"/knowledgebases/{KB}/retrieve", body, key=key)
    return out, round(time.time() - t0, 2)


def retrieve(args):
    q = questions()[0]
    key = os.environ.get("SEARCH_QUERY_KEY")                       # a query key is enough for retrieve
    out, secs = retrieve_once(q["question"], key)
    refs = [{"docKey": r.get("docKey"), "title": (r.get("sourceData") or {}).get("title"),
             "source_path": (r.get("sourceData") or {}).get("source_path"),
             "rerankerScore": r.get("rerankerScore")} for r in out.get("references", [])]
    print(f"{q['id']} {q['question']!r}: {[r['title'] for r in refs]} ({secs} s)")
    save(args, {"one": {"id": q["id"], "question": q["question"], "seconds": secs, "query_key": bool(key),
                        "references": refs, "activity": [a.get("type") for a in out.get("activity", [])]}})


# ---- 3. the knowledge base as an agent tool, through its MCP endpoint
def kb_tool(connection_id):
    from azure.ai.projects.models import MCPTool
    return MCPTool(server_label="nexa_ops_kb",
                   server_url=f"{base()}/knowledgebases/{KB}/mcp?{PREVIEW}",
                   project_connection_id=connection_id,
                   allowed_tools=["knowledge_base_retrieve"],
                   require_approval="never")


def kb_agent(args):
    from azure.ai.projects.models import PromptAgentDefinition
    with project_client() as project:
        conn = project.connections.get(KB_CONNECTION)
        agent = project.agents.create_version(agent_name=KB_AGENT, definition=PromptAgentDefinition(
            model=args.deployment, instructions=INSTRUCTIONS, tools=[kb_tool(conn.id)]))
        runs = ask_all(project, agent.name, "kb")
    save(args, {"agent": {"name": agent.name, "version": agent.version, "model": args.deployment},
                "compare": runs})


def cleanup(_):
    with project_client() as project:
        for name in (TOOL_AGENT, KB_AGENT):
            try:
                project.agents.delete(agent_name=name)
            except Exception as e:  # noqa: BLE001  (already gone)
                print(f"{name}: {e.__class__.__name__}")
    call("DELETE", f"/knowledgebases/{KB}", ok=(204, 404), api=PREVIEW)
    call("DELETE", f"/knowledgesources/{KS}", ok=(204, 404), api=PREVIEW)
    call("DELETE", f"/indexes/{INDEX}", ok=(204, 404))
    print("removed the two agents, the knowledge base, the knowledge source and the index")


def save(args, result):
    if args.save:
        path = Path(args.save)
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        saved.update(result)
        path.write_text(json.dumps(saved, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["index", "tool", "kb", "retrieve", "kb-agent", "cleanup"])
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--save")
    a = ap.parse_args()
    {"index": index, "tool": tool, "kb": kb, "retrieve": retrieve, "kb-agent": kb_agent, "cleanup": cleanup}[
        a.command](a)


if __name__ == "__main__":
    main()
