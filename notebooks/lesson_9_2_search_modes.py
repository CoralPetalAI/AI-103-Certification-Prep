"""Lesson 9.2: vectors in the Nexa Air operations index, then four ways to ask it: keyword, vector, hybrid and
semantic ranking, with filters, and a grounded answer that cites its sources.

Run it from the root of your fork, on the index you built in Lab 9.1. Lab 9.2 in Resources/ goes through it step by
step:

    python notebooks/lesson_9_2_search_modes.py vectors                     # vector field, profile, semantic config
    python notebooks/lesson_9_2_search_modes.py embed --save embed_run.json # embed every document, merge the vectors
    python notebooks/lesson_9_2_evaluate.py --save eval_run.json            # four modes on the fifty questions
    python notebooks/lesson_9_2_search_modes.py ground --question "..." --save ground_run.json
    python notebooks/lesson_9_2_search_modes.py copy                        # to a Basic service, with a vectorizer
    python notebooks/lesson_9_2_search_modes.py cleanup                     # says how to drop the vectors again

It reads these variables:

    SEARCH_ENDPOINT, SEARCH_ADMIN_KEY   your Free search service, as in Lab 9.1
    OPENAI_ENDPOINT                     https://<your-foundry-resource>.openai.azure.com, with the deployments
                                        text-embedding-3-small and gpt-5.4-mini
    TARGET_ENDPOINT, TARGET_ADMIN_KEY   for copy only: the Basic service

A Free search service has no managed identity, so it can't call your embedding model unless the model takes keys, and
your lab's takes none. That's why your code embeds each question and sends the vector. On Basic and above, `copy`
adds an Azure OpenAI vectorizer that uses the service's managed identity (role Cognitive Services OpenAI User on the
model's resource): your code sends the text, and the index embeds it. `copy` reuses the vectors that `embed` saved in
embeddings_cache.json, so it doesn't pay for them twice.
"""
import argparse
import json
import os
import time
from functools import lru_cache
from pathlib import Path

import requests
from azure.identity import DefaultAzureCredential

API = "api-version=2026-10-01"
INDEX = "nexa-ops"
EMBED_MODEL = "text-embedding-3-small"
CHAT_MODEL = "gpt-5.4-mini"
MAX_CHARS = 8000             # the model reads up to 8,191 tokens; the first 8,000 characters carry the topic
CACHE = Path(os.environ.get("VECTOR_CACHE", "embeddings_cache.json"))   # local only, never committed
CREDENTIAL = DefaultAzureCredential()

# ---- the vector field: 1,536 numbers per document, searched through a profile (VECTOR_FIELD)
VECTOR_FIELD = {"name": "content_vector", "type": "Collection(Edm.Single)", "searchable": True,
                "retrievable": False,               # search it, never return it ("stored": false only at creation)
                "dimensions": 1536, "vectorSearchProfile": "vec-profile"}
ALGORITHMS = [
    {"name": "hnsw-cosine", "kind": "hnsw",                         # approximate neighbors, fast
     "hnswParameters": {"metric": "cosine", "m": 4, "efConstruction": 400, "efSearch": 500}},
    {"name": "exact-cosine", "kind": "exhaustiveKnn",               # every vector compared: exact, slower
     "exhaustiveKnnParameters": {"metric": "cosine"}},
]
VECTORIZER = {"name": "openai-small", "kind": "azureOpenAI",        # no apiKey: the service's managed identity
              "azureOpenAIParameters": {"resourceUri": None, "deploymentId": EMBED_MODEL, "modelName": EMBED_MODEL}}
SEMANTIC = {"defaultConfiguration": "ops-semantic", "configurations": [{
    "name": "ops-semantic",
    "prioritizedFields": {"titleField": {"fieldName": "title"},
                          "prioritizedContentFields": [{"fieldName": "content"}],
                          "prioritizedKeywordsFields": []}}]}      # keyword fields, if your index has them


def base():
    return os.environ["SEARCH_ENDPOINT"].rstrip("/")


def call(method, path, body=None, ok=(200, 201, 204), endpoint=None, key=None):
    r = requests.request(method, f"{(endpoint or base()).rstrip('/')}{path}{'&' if '?' in path else '?'}{API}",
                         headers={"api-key": key or os.environ["SEARCH_ADMIN_KEY"],
                                  "Content-Type": "application/json"}, json=body)
    if r.status_code not in ok:
        raise SystemExit(f"{method} {path}: {r.status_code} {r.text[:400]}")
    return r.json() if r.content else {}


def openai(path, body):
    tok = CREDENTIAL.get_token("https://cognitiveservices.azure.com/.default").token
    for _ in range(12):                                             # a small deployment answers 429 when busy
        r = requests.post(f"{os.environ['OPENAI_ENDPOINT'].rstrip('/')}/openai/v1/{path}", json=body,
                          headers={"Authorization": f"Bearer {tok}"})
        if r.status_code != 429:
            break
        time.sleep(int(r.headers.get("retry-after", "10")) + 1)
    r.raise_for_status()
    return r.json()


def embed(texts):
    """text-embedding-3-small: one 1,536-number vector per text, and the tokens it read."""
    out = openai("embeddings", {"model": EMBED_MODEL, "input": texts})
    return [d["embedding"] for d in out["data"]], out["usage"]["total_tokens"]


@lru_cache(maxsize=None)
def embed_query(q):                                                 # one call per question, reused by every mode
    return tuple(embed([q])[0][0])


def add_vectorizer(vs):
    vs["vectorizers"] = [{**VECTORIZER, "azureOpenAIParameters": {
        **VECTORIZER["azureOpenAIParameters"], "resourceUri": os.environ["OPENAI_ENDPOINT"].rstrip("/")}}]
    vs["profiles"][0]["vectorizer"] = VECTORIZER["name"]


def vectors(args):
    idx = call("GET", f"/indexes/{INDEX}")
    before = len(idx["fields"])
    if not any(f["name"] == VECTOR_FIELD["name"] for f in idx["fields"]):
        idx["fields"].append(VECTOR_FIELD)                          # a new field: no rebuild, no reload
    vs = {"algorithms": ALGORITHMS, "profiles": [{"name": "vec-profile", "algorithm": "hnsw-cosine"}]}
    if args.vectorizer:
        add_vectorizer(vs)
    idx["vectorSearch"], idx["semantic"] = vs, SEMANTIC
    idx.pop("@odata.etag", None); idx.pop("@odata.context", None)
    call("PUT", f"/indexes/{INDEX}", idx)
    print(f"{INDEX}: {before} -> {len(idx['fields'])} fields, profile vec-profile"
          f"{' with vectorizer ' + VECTORIZER['name'] if args.vectorizer else ''}, semantic config ops-semantic")


def all_docs(endpoint=None, key=None):
    r = call("POST", f"/indexes/{INDEX}/docs/search", {"search": "*", "top": 1000, "count": True},
             endpoint=endpoint, key=key)
    return [{k: v for k, v in d.items() if not k.startswith("@")} for d in r["value"]]


def push(docs, endpoint=None, key=None):
    for i in range(0, len(docs), 50):
        r = call("POST", f"/indexes/{INDEX}/docs/index",
                 {"value": [{"@search.action": "mergeOrUpload", **d} for d in docs[i:i + 50]]},
                 endpoint=endpoint, key=key)
        assert all(x["status"] for x in r["value"]), r


def embed_docs(args):
    docs, t0, tokens, cache = all_docs(), time.time(), 0, {}
    texts = [f"{d['title']}\n\n{(d.get('content') or '')[:MAX_CHARS]}" for d in docs]
    for i in range(0, len(docs), 8):                                # eight documents per call
        vecs, used = embed(texts[i:i + 8])
        tokens += used
        cache.update({d["id"]: v for d, v in zip(docs[i:i + 8], vecs)})
    embed_s = time.time() - t0
    push([{"id": k, "content_vector": v} for k, v in cache.items()])
    CACHE.write_text(json.dumps(cache))
    time.sleep(5)
    st = call("GET", f"/indexes/{INDEX}/stats")
    return {"model": EMBED_MODEL, "dimensions": len(next(iter(cache.values()))), "documents": len(cache),
            "tokens": tokens, "embed_seconds": round(embed_s, 2), "total_seconds": round(time.time() - t0, 2),
            "documentCount": st["documentCount"], "storageSize": st["storageSize"],
            "vectorIndexSize": st.get("vectorIndexSize")}


def copy(args):
    """Fill the same index on another service (e.g. Basic with a vectorizer) from this one, reusing the vectors."""
    tgt = {"endpoint": os.environ["TARGET_ENDPOINT"], "key": os.environ["TARGET_ADMIN_KEY"]}
    idx = call("GET", f"/indexes/{INDEX}")
    idx.pop("@odata.etag", None); idx.pop("@odata.context", None)
    add_vectorizer(idx["vectorSearch"])                             # the copy embeds query text itself
    call("PUT", f"/indexes/{INDEX}", idx, **tgt)
    cache, docs = json.loads(CACHE.read_text()), all_docs()
    push([{**d, "content_vector": cache[d["id"]]} for d in docs], **tgt)
    print(f"copied {len(docs)} documents to {os.environ['TARGET_ENDPOINT']}")


# ---- four ways to ask: each returns the request body; ask() sends it and times it
SELECT = "id,title,source_type,content"


def keyword(q, top=5):
    return {"search": q, "searchFields": "title,content", "queryType": "simple", "select": SELECT, "top": top}


def vector_query(q, k=50, kind="client"):
    if kind == "text":                                              # the index's vectorizer embeds the text
        return {"kind": "text", "text": q, "fields": "content_vector", "k": k}
    return {"kind": "vector", "vector": list(embed_query(q)), "fields": "content_vector", "k": k}


def vector(q, top=5, kind="client"):
    return {"vectorQueries": [vector_query(q, kind=kind)], "select": SELECT, "top": top}


def hybrid(q, top=5, kind="client"):                                # keyword + vector, merged by RRF
    return {"search": q, "searchFields": "title,content", "vectorQueries": [vector_query(q, kind=kind)],
            "select": SELECT, "top": top}


def semantic(q, top=5, kind="client"):                              # hybrid, then the top 50 reranked
    return {**hybrid(q, top, kind), "queryType": "semantic", "semanticConfiguration": "ops-semantic",
            "captions": "extractive", "answers": "extractive|count-3"}


def filters(q, flt, mode, k=5, kind="client"):                      # $filter, before or after the vector search
    return {"vectorQueries": [vector_query(q, k=k, kind=kind)], "filter": flt, "vectorFilterMode": mode,
            "select": SELECT, "top": k}


def ask(body, endpoint=None, key=None):
    t0 = time.perf_counter()
    r = call("POST", f"/indexes/{INDEX}/docs/search", body, endpoint=endpoint, key=key)
    return r, round((time.perf_counter() - t0) * 1000, 1)


# ---- ground: the top five passages, with their ids, into the prompt; the answer cites them
PROMPT = ("Answer the question from the sources only, in at most three sentences. Cite each fact with its source id "
          "in square brackets, like [MX-001]. If the sources don't answer it, say so.")


def ground(args):
    q = args.question or json.loads(Path(args.eval_run).read_text())["opener_query"]["query"]
    r, ms = ask(semantic(q))
    sources = [{"id": Path(d["title"]).stem, "caption": (d.get("@search.captions") or [{}])[0].get("text"),
                "reranker": round(d["@search.rerankerScore"], 3), "text": (d.get("content") or "")[:1500]}
               for d in r["value"]]
    ctx = "\n\n".join(f"[{s['id']}]\n{s['text']}" for s in sources)
    out = openai("chat/completions", {"model": CHAT_MODEL, "messages": [
        {"role": "system", "content": PROMPT}, {"role": "user", "content": f"Sources:\n{ctx}\n\nQuestion: {q}"}]})
    return {"question": q, "query": "hybrid + semantic, top 5", "search_ms": ms,
            "sources": [{k: v for k, v in s.items() if k != "text"} for s in sources],
            "answer": out["choices"][0]["message"]["content"], "usage": out["usage"]}


def cleanup(_=None):
    idx = call("GET", f"/indexes/{INDEX}")
    print("A field can't be removed from an index in place: to drop the vectors, run Lesson 9.1's cleanup and "
          f"rebuild. {INDEX} has {len(idx['fields'])} fields; the cache file {CACHE} can be deleted by hand.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["vectors", "embed", "copy", "ground", "cleanup"])
    ap.add_argument("--vectorizer", action="store_true")
    ap.add_argument("--question")
    ap.add_argument("--eval-run", default="eval_run.json")
    ap.add_argument("--save")
    a = ap.parse_args()
    res = {"vectors": vectors, "embed": embed_docs, "copy": copy, "ground": ground, "cleanup": cleanup}[a.cmd](a)
    if res is not None:
        text = json.dumps(res, indent=1, ensure_ascii=False)
        Path(a.save).write_text(text + "\n", encoding="utf-8") if a.save else print(text)
