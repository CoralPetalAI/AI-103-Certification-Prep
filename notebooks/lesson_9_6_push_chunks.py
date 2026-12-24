"""Lab 9.6: push the chunks of the baggage policy into your operations index, and look them up again.

It takes the policy's markdown that lesson_9_6_cu_rag.py has already read (.cu_cache/, no second payment), cuts it with that
script's own chunks_of, embeds the chunks with text-embedding-3-small, and uploads them as Lesson 9.1 did, with
mergeOrUpload: a second run updates, it doesn't duplicate.

Run it from the root of your fork, after `python notebooks/lesson_9_6_cu_rag.py rag`. Lab 9.6 in Resources/ goes through it:

    python notebooks/lesson_9_6_push_chunks.py push                      # 16 chunks into nexa-ops
    python notebooks/lesson_9_6_push_chunks.py ask "What does a complete claim include?"
    python notebooks/lesson_9_6_push_chunks.py remove                    # takes these chunks out again

It reads FOUNDRY_PROJECT_ENDPOINT, SEARCH_ENDPOINT and SEARCH_ADMIN_KEY. `push` adds one field to the index, `pages`, if it
isn't there yet: a new field needs no rebuild. The vectors go into `content_vector`, the field of Lesson 9.2. If your index
doesn't have that one, the chunks go in without vectors, and `ask` searches by keyword only.
"""
import argparse
import os

import requests

import lesson_9_6_cu_rag as cu

API = "api-version=2026-10-01"
INDEX = "nexa-ops"
PAGES = {"name": "pages", "type": "Collection(Edm.Int32)", "searchable": False, "filterable": True, "facetable": False}


def call(method, path, body=None):
    r = requests.request(method, f"{os.environ['SEARCH_ENDPOINT'].rstrip('/')}{path}?{API}", json=body, timeout=60,
                         headers={"api-key": os.environ["SEARCH_ADMIN_KEY"], "Content-Type": "application/json"})
    if not r.ok:
        raise SystemExit(f"{method} {path}: {r.status_code} {r.text[:400]}")
    return r.json() if r.content else {}


def chunks():
    """The sixteen chunks, cut from the saved markdown: heading path, text, page numbers, source."""
    policy = cu.analyze("prebuilt-documentSearch", cu.POLICY)["result"]["contents"][0]
    return [{**d, "source_path": cu.POLICY.as_posix()} for d in cu.chunks_of(policy, cu.POLICY)]


def fields():
    index = call("GET", f"/indexes/{INDEX}")
    return index, {f["name"] for f in index["fields"]}


def push(_):
    index, names = fields()
    if "pages" not in names:
        index["fields"].append(PAGES)                               # a new field: no rebuild, no reload
        call("PUT", f"/indexes/{INDEX}", {k: v for k, v in index.items() if not k.startswith("@odata")})
    docs, tokens = chunks(), 0
    if "content_vector" in names:
        vectors, tokens = cu.embed([f"{d['title']}\n{d['content']}" for d in docs])
        docs = [{**d, "content_vector": v} for d, v in zip(docs, vectors)]
    done = call("POST", f"/indexes/{INDEX}/docs/index", {"value": [{"@search.action": "mergeOrUpload", **d} for d in docs]})
    print(f"{sum(d['status'] for d in done['value'])} of {len(docs)} chunks in {INDEX},",
          f"embedded with {tokens} tokens" if tokens else "without vectors: the index has no field content_vector")


def ask(args):
    _, names = fields()
    body = {"search": args.question, "top": 3, "select": "title,source_type,source_path" + (",pages" if "pages" in names else "")}
    if "content_vector" in names:                                   # hybrid: keywords and vectors, as in Lesson 9.2
        body["vectorQueries"] = [{"kind": "vector", "vector": cu.embed([args.question])[0][0], "fields": "content_vector", "k": 50}]
    for n, hit in enumerate(call("POST", f"/indexes/{INDEX}/docs/search", body)["value"], 1):
        print(n, "|", hit["title"], "| pages", hit.get("pages") or "-", "|", hit["source_path"])


def remove(_):
    call("POST", f"/indexes/{INDEX}/docs/index", {"value": [{"@search.action": "delete", "id": d["id"]} for d in chunks()]})
    print(f"the chunks of the baggage policy are out of {INDEX}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["push", "ask", "remove"])
    ap.add_argument("question", nargs="?", default="What does a complete claim include?")
    a = ap.parse_args()
    {"push": push, "ask": ask, "remove": remove}[a.step](a)
