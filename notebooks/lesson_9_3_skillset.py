"""Lesson 9.3: a skillset for Nexa Air's maintenance and ground-equipment documents: OCR for the scanned pages, Text
Merge, Text Split into chunks, the Azure OpenAI Embedding skill on each chunk, and index projections that write one
search document per chunk. Then the run, and the fifty labeled questions before and after OCR.

Run it from the root of your fork, on a Basic search service whose system-assigned identity holds the role Cognitive
Services OpenAI User on your Foundry resource. Lab 9.3 in Resources/ goes through it step by step:

    python notebooks/lesson_9_3_skillset.py create --no-ocr        # the same flow without OCR (the "before")
    python notebooks/lesson_9_3_skillset.py status --save ingest_noocr_run.json
    python notebooks/lesson_9_3_skillset.py eval --save eval_before_ocr.json
    python notebooks/lesson_9_3_skillset.py create                 # with OCR: two indexers, from an empty index
    python notebooks/lesson_9_3_skillset.py status --save ingest_run.json
    python notebooks/lesson_9_3_skillset.py ocr --doc MX-005 --save ocr_run.json
    python notebooks/lesson_9_3_skillset.py eval --save eval_after_ocr.json
    python notebooks/lesson_9_3_skillset.py cleanup                # indexers, skillsets, index, data source

It reads these variables:

    SEARCH_ENDPOINT, SEARCH_ADMIN_KEY   your Basic search service, not the Free one
    OPENAI_ENDPOINT                     https://<your-foundry-resource>.openai.azure.com, with the deployment
                                        text-embedding-3-small
    SEARCH_BLOB_CONNECTION              how the data source connects to your container, as in Lab 9.1

Cost: the free allowance is 20 documents per indexer per day for a skillset with a billable skill such as OCR, and it
counts every document that passes through, images or not. So the 42 PDFs go through a text indexer with no billable
skill, and only the 18 scanned pages through the OCR indexer. Text Split and Text Merge are free, the embedding skill
bills your model by the token, and image extraction is billed by the search service, about $1 for a thousand images.
The Basic service itself costs money every hour, used or not.
"""
import argparse
import csv
import json
import os
import statistics
import time
from collections import OrderedDict, defaultdict
from datetime import datetime
from pathlib import Path

import requests

API = "api-version=2026-10-01"
CONTAINER = "m9-search-content"
NAMES = {"datasource": "nexa-mx-blob", "index": "nexa-mx-chunks"}
# two indexers into one chunk index: free text extraction for the PDFs, OCR only for the scanned pages, because the
# free allowance counts every document that passes through a skillset with a billable skill (20 a day per indexer)
FLOWS = {"text": {"indexer": "nexa-mx-text", "skillset": "nexa-mx-text-skills"},
         "ocr": {"indexer": "nexa-mx-ocr", "skillset": "nexa-mx-ocr-skills"}}
EMBED_MODEL = "text-embedding-3-small"
LABELS = Path("Datasets/search_relevance_labels.csv")
K = 5


def base():
    return os.environ["SEARCH_ENDPOINT"].rstrip("/")


def call(method, path, body=None, ok=(200, 201, 204)):
    r = requests.request(method, f"{base()}{path}{'&' if '?' in path else '?'}{API}",
                         headers={"api-key": os.environ["SEARCH_ADMIN_KEY"], "Content-Type": "application/json"},
                         json=body)
    if r.status_code not in ok:
        raise SystemExit(f"{method} {path}: {r.status_code} {r.text[:600]}")
    return r.json() if r.content else {}


# ---- the chunk index: one search document per chunk, with its parent's id and title repeated on each
INDEX = {
    "name": NAMES["index"],
    "fields": [
        {"name": "chunk_id", "type": "Edm.String", "key": True, "searchable": True, "analyzer": "keyword",
         "sortable": True, "filterable": True},
        {"name": "parent_id", "type": "Edm.String", "filterable": True, "searchable": False},
        {"name": "title", "type": "Edm.String", "searchable": True, "filterable": True},
        {"name": "chunk", "type": "Edm.String", "searchable": True, "analyzer": "en.microsoft"},
        {"name": "chunk_vector", "type": "Collection(Edm.Single)", "searchable": True, "retrievable": False,
         "dimensions": 1536, "vectorSearchProfile": "chunk-profile"},
        {"name": "equipment", "type": "Collection(Edm.String)", "searchable": False, "filterable": True,
         "facetable": True},                                             # filled by the custom skill (custom_skill.py)
    ],
    "vectorSearch": {
        "algorithms": [{"name": "hnsw-cosine", "kind": "hnsw", "hnswParameters": {"metric": "cosine"}}],
        "vectorizers": [{"name": "openai-small", "kind": "azureOpenAI",          # the same model at query time
                         "azureOpenAIParameters": {"resourceUri": None, "deploymentId": EMBED_MODEL,
                                                   "modelName": EMBED_MODEL}}],
        "profiles": [{"name": "chunk-profile", "algorithm": "hnsw-cosine", "vectorizer": "openai-small"}],
    },
}

# ---- OCR: read the text in each normalized image, then merge it back into the document's text in reading order
OCR = {"@odata.type": "#Microsoft.Skills.Vision.OcrSkill", "name": "ocr",
       "context": "/document/normalized_images/*", "defaultLanguageCode": "en", "detectOrientation": True,
       "inputs": [{"name": "image", "source": "/document/normalized_images/*"}],
       "outputs": [{"name": "text", "targetName": "text"}]}
MERGE = {"@odata.type": "#Microsoft.Skills.Text.MergeSkill", "name": "merge", "context": "/document",
         "insertPreTag": " ", "insertPostTag": " ",
         "inputs": [{"name": "text", "source": "/document/content"},
                    {"name": "itemsToInsert", "source": "/document/normalized_images/*/text"},
                    {"name": "offsets", "source": "/document/normalized_images/*/contentOffset"}],
         "outputs": [{"name": "mergedText", "targetName": "merged_content"}]}

# ---- SPLIT: pages of at most 300 characters (our documents are short), 60 shared
SPLIT = {"@odata.type": "#Microsoft.Skills.Text.SplitSkill", "name": "split", "context": "/document",
         "textSplitMode": "pages", "maximumPageLength": 300, "pageOverlapLength": 60,
         "inputs": [{"name": "text", "source": "/document/merged_content"}],
         "outputs": [{"name": "textItems", "targetName": "pages"}]}

# ---- EMBED: one vector per chunk, from the model the index's vectorizer uses (no key: the service's identity)
EMBED = {"@odata.type": "#Microsoft.Skills.Text.AzureOpenAIEmbeddingSkill", "name": "embed",
         "context": "/document/pages/*", "resourceUri": None, "deploymentId": EMBED_MODEL,
         "modelName": EMBED_MODEL, "dimensions": 1536,
         "inputs": [{"name": "text", "source": "/document/pages/*"}],
         "outputs": [{"name": "embedding", "targetName": "vector"}]}

# ---- PROJECTIONS: each chunk becomes its own search document; the parent documents aren't indexed
PROJECTIONS = {
    "selectors": [{"targetIndexName": NAMES["index"], "parentKeyFieldName": "parent_id",
                   "sourceContext": "/document/pages/*",
                   "mappings": [{"name": "chunk", "source": "/document/pages/*"},
                                {"name": "chunk_vector", "source": "/document/pages/*/vector"},
                                {"name": "title", "source": "/document/metadata_storage_name"}]}],
    "parameters": {"projectionMode": "skipIndexingParentDocuments"},
}


def skillset(flow):
    split = json.loads(json.dumps(SPLIT))
    embed = dict(EMBED, resourceUri=os.environ["OPENAI_ENDPOINT"].rstrip("/"))
    skills = [OCR, MERGE, split, embed]
    if flow == "text":                              # no images to read: the text is split as it is
        split["inputs"][0]["source"] = "/document/content"
        skills = [split, embed]
    return {"name": FLOWS[flow]["skillset"], "description": f"Nexa Air maintenance, {flow} flow",
            "skills": skills, "indexProjections": PROJECTIONS}


def indexer(flow, extensions=None):
    config = {"dataToExtract": "contentAndMetadata", "parsingMode": "default",
              "imageAction": "generateNormalizedImages" if flow == "ocr" else "none"}
    if extensions:
        config["indexedFileNameExtensions"] = extensions
    return {"name": FLOWS[flow]["indexer"], "dataSourceName": NAMES["datasource"], "targetIndexName": NAMES["index"],
            "skillsetName": FLOWS[flow]["skillset"], "parameters": {"configuration": config}}


def create(ocr=True):
    for f in FLOWS.values():                                         # start clean, so a rerun is a fresh run
        call("DELETE", f"/indexers/{f['indexer']}", ok=(204, 404))
        call("DELETE", f"/skillsets/{f['skillset']}", ok=(204, 404))
    call("DELETE", f"/indexes/{NAMES['index']}", ok=(204, 404))
    call("PUT", f"/datasources/{NAMES['datasource']}",
         {"name": NAMES["datasource"], "type": "azureblob",
          "credentials": {"connectionString": os.environ["SEARCH_BLOB_CONNECTION"]},
          "container": {"name": CONTAINER, "query": "maintenance"}})   # the 60 maintenance documents only
    index = json.loads(json.dumps(INDEX))
    index["vectorSearch"]["vectorizers"][0]["azureOpenAIParameters"]["resourceUri"] = \
        os.environ["OPENAI_ENDPOINT"].rstrip("/")
    call("PUT", f"/indexes/{NAMES['index']}", index)
    call("PUT", f"/skillsets/{FLOWS['text']['skillset']}", skillset("text"))
    call("PUT", f"/indexers/{FLOWS['text']['indexer']}",                # creating it starts the first run
         indexer("text", ".pdf" if ocr else None))                      # without OCR: every file, as it is
    if ocr:
        call("PUT", f"/skillsets/{FLOWS['ocr']['skillset']}", skillset("ocr"))
        call("PUT", f"/indexers/{FLOWS['ocr']['indexer']}", indexer("ocr", ".png"))   # the 18 scanned pages
    print(f"created with OCR {'on' if ocr else 'off'}; the indexers are running")


def chunks(select="chunk_id,parent_id,title,chunk"):
    out, skip = [], 0
    while True:
        r = call("POST", f"/indexes/{NAMES['index']}/docs/search",
                 {"search": "*", "select": select, "top": 1000, "skip": skip, "orderby": "chunk_id asc"})
        out += r["value"]
        if len(r["value"]) < 1000:
            return out
        skip += 1000


def run_result(name):
    skillset_name = call("GET", f"/indexers/{name}")["skillsetName"]
    while True:
        last = call("GET", f"/indexers/{name}/status").get("lastResult") or {}
        if last.get("status") not in (None, "inProgress"):
            break
        time.sleep(10)
    t = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00"))
    return {"status": last["status"], "errorMessage": last.get("errorMessage"),
            "itemsProcessed": last["itemsProcessed"], "itemsFailed": last["itemsFailed"],
            "startTime": last["startTime"], "endTime": last["endTime"],
            "seconds": round((t(last["endTime"]) - t(last["startTime"])).total_seconds(), 1),
            "warnings": [w.get("message") for w in last.get("warnings", [])],
            "errors": [e.get("errorMessage") for e in last.get("errors", [])],
            "skills": [s["name"] for s in call("GET", f"/skillsets/{skillset_name}")["skills"]]}


def existing_flows():
    names = {i["name"] for i in call("GET", "/indexers?$select=name")["value"]}
    return [f["indexer"] for f in FLOWS.values() if f["indexer"] in names]


def status(save=None, names=None):
    runs = {name: run_result(name) for name in (names or existing_flows())}
    time.sleep(5)                                                  # let the last chunks become searchable
    rows = chunks("chunk_id,title")
    per_doc = defaultdict(int)
    for c in rows:
        per_doc[c["title"]] += 1
    out = {"service": base().split("//")[1].split(".")[0], "indexers": runs,
           "chunks": len(rows), "documents_with_chunks": len(per_doc),
           "chunks_per_document": dict(sorted(per_doc.items()))}
    print(json.dumps({k: v for k, v in out.items() if k != "chunks_per_document"}, indent=1)[:1500])
    if save:
        Path(save).write_text(json.dumps(out, indent=1), encoding="utf-8")


def ocr_sample(doc, save=None):
    rows = [c for c in chunks() if Path(c["title"]).stem == doc]
    out = {"doc": doc, "chunks": [c["chunk"] for c in rows]}
    print(json.dumps(out, indent=1))
    if save:
        Path(save).write_text(json.dumps(out, indent=1), encoding="utf-8")


# ---- the fifty questions: hybrid (keyword + the index's vectorizer) over chunks, scored per document
def load_labels():
    qs = OrderedDict()
    for row in csv.DictReader(LABELS.open(encoding="utf-8")):
        q = qs.setdefault(row["query_id"], {"query": row["query"], "grades": {}})
        q["grades"][row["doc_id"]] = int(row["grade"])
    return qs


def ranked_docs(query, mode, top=50):
    body = {"search": query, "select": "title", "top": top,
            "scoringStatistics": "global"}            # word statistics over the whole index, not per shard: fairer
                                                     # when a small index is rebuilt and compared
    if mode == "hybrid":
        body["vectorQueries"] = [{"kind": "text", "text": query, "fields": "chunk_vector", "k": top}]
    seen = []
    for d in call("POST", f"/indexes/{NAMES['index']}/docs/search", body)["value"]:
        doc = Path(d["title"]).stem
        if doc not in seen:                                         # a document counts once, at its best chunk
            seen.append(doc)
    return seen


def evaluate(save=None):
    qs, rows = load_labels(), {}
    for qid, q in qs.items():
        rows[qid] = {}
        for mode in ("keyword", "hybrid"):
            r = ranked_docs(q["query"], mode)
            best = max(q["grades"], key=q["grades"].get)
            rows[qid][mode] = {"ranked": r[:10], "recall": len(set(r[:K]) & set(q["grades"])) / len(q["grades"]),
                               "best_rank": r.index(best) + 1 if best in r else None}
    mean = lambda ids, m: round(statistics.mean(rows[q][m]["recall"] for q in ids), 4)
    out = {"service": base().split("//")[1].split(".")[0], "index": NAMES["index"],
           "flows": existing_flows(), "questions": len(qs), "k": K,
           "recall_at_5": {m: mean(rows, m) for m in ("keyword", "hybrid")},
           "best_in_top5": {m: sum((rows[q][m]["best_rank"] or 99) <= K for q in rows) for m in ("keyword", "hybrid")},
           "per_question": rows}
    print(json.dumps({k: v for k, v in out.items() if k != "per_question"}, indent=1))
    if save:
        Path(save).write_text(json.dumps(out, indent=1), encoding="utf-8")


def cleanup():
    for f in FLOWS.values():
        call("DELETE", f"/indexers/{f['indexer']}", ok=(204, 404))
        call("DELETE", f"/skillsets/{f['skillset']}", ok=(204, 404))
    for kind, name in (("indexes", NAMES["index"]), ("datasources", NAMES["datasource"])):
        call("DELETE", f"/{kind}/{name}", ok=(204, 404))
    print("removed the indexers, skillsets, index and data source")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["create", "status", "ocr", "eval", "cleanup"])
    ap.add_argument("--no-ocr", action="store_true")
    ap.add_argument("--doc", default="MX-043")
    ap.add_argument("--indexer", action="append", help="status of these indexers (default: this lesson's)")
    ap.add_argument("--save")
    a = ap.parse_args()
    {"create": lambda: create(not a.no_ocr), "status": lambda: status(a.save, a.indexer),
     "ocr": lambda: ocr_sample(a.doc, a.save), "eval": lambda: evaluate(a.save),
     "cleanup": cleanup}[a.step]()
