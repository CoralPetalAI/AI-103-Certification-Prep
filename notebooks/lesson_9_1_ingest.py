"""Lesson 9.1: pull Nexa Air's policy library and its maintenance and ground-equipment documents from Blob Storage into
one Foundry IQ (Azure AI Search) index, with a data source, an index schema and an indexer.

Then it reads the indexer's run history, counts the documents by kind, compares the index's storage with the Free
tier's, and runs a first search.

Run it from the root of your fork, after `python generate_data.py`, with the storage account and the Free search
service of Lab 9.1. The lab in Resources/ goes through it step by step:

    python notebooks/lesson_9_1_ingest.py upload                         # the 96 documents into your container
    python notebooks/lesson_9_1_ingest.py create                         # data source, index, indexer (it runs)
    python notebooks/lesson_9_1_ingest.py status --save indexer_run.json # the run, and the documents by kind
    python notebooks/lesson_9_1_media_to_text.py ...                     # photos, calls and clips: see that file
    python notebooks/lesson_9_1_ingest.py stats --save index_stats.json  # documents by kind, storage vs 50 MB
    python notebooks/lesson_9_1_ingest.py search --save first_search.json
    python notebooks/lesson_9_1_ingest.py cleanup                        # indexer, data source and index

It reads these variables:

    SEARCH_ENDPOINT          https://<your-search-service>.search.windows.net
    SEARCH_ADMIN_KEY         the admin key of that service
    STORAGE_ACCOUNT_URL      https://<your-storage>.blob.core.windows.net (upload signs in with `az login`)
    SEARCH_BLOB_CONNECTION   how the data source connects to the container: here a SAS that can only read and list

A Free service has no managed identity, so its data source connects with a SAS or with the storage account's
connection string (AZURE_STORAGE_CONNECTION_STRING, if you'd rather use that for both). Basic and above can connect
with the search service's managed identity. Everything here is free on the Free tier: the indexer cracks the files
itself, with no skillset and no Foundry Tools.

Labs 9.2 to 9.4 and 10.3 go on with the container `m9-search-content` and the index `nexa-ops`.
"""
import argparse
import json
import os
import time
from pathlib import Path

import requests

API = "api-version=2026-10-01"
CONTAINER = "m9-search-content"
INDEX = "nexa-ops"
DOCS = Path("Datasets/documents")

# ---- the five kinds of content: where each lives and how it reaches the index
SOURCES = {
    "policy":      {"path": DOCS / "policy",      "route": "pull: blob indexer"},
    "maintenance": {"path": DOCS / "maintenance", "route": "pull: blob indexer"},
    "photo":       {"path": Path("Datasets/media/images/scenes"), "route": "push: Content Understanding, then the API"},
    "call":        {"path": Path("Datasets/media/calls"),         "route": "push: Content Understanding, then the API"},
    "clip":        {"path": Path("Datasets/media/clips"),         "route": "push: Content Understanding, then the API"},
}

# ---- the index schema: every attribute set on purpose (most of them cost space)
INDEX_FIELDS = [
    {"name": "id", "type": "Edm.String", "key": True, "searchable": False, "filterable": True,
     "sortable": False, "facetable": False},
    {"name": "title", "type": "Edm.String", "searchable": True, "analyzer": "en.microsoft",
     "filterable": False, "sortable": False, "facetable": False},
    {"name": "content", "type": "Edm.String", "searchable": True, "analyzer": "en.microsoft",
     "filterable": False, "sortable": False, "facetable": False},
    {"name": "source_type", "type": "Edm.String", "searchable": False, "filterable": True,
     "sortable": False, "facetable": True},
    {"name": "source_path", "type": "Edm.String", "searchable": False, "filterable": False,
     "sortable": False, "facetable": False},
    {"name": "last_modified", "type": "Edm.DateTimeOffset", "filterable": True, "sortable": True,
     "facetable": False},
    {"name": "start_seconds", "type": "Edm.Double", "filterable": True, "sortable": True, "facetable": False},
]

DATA_SOURCE = {
    "name": "nexa-ops-blob",
    "type": "azureblob",
    "credentials": {"connectionString": None},          # filled from the environment, never written to a file
    "container": {"name": CONTAINER},
}

INDEXER = {
    "name": "nexa-ops-docs",
    "dataSourceName": DATA_SOURCE["name"],
    "targetIndexName": INDEX,
    "schedule": {"interval": "P1D"},                    # once a day; the Free tier's shortest is five minutes
    "parameters": {"configuration": {"dataToExtract": "contentAndMetadata", "parsingMode": "default"}},
    "fieldMappings": [
        {"sourceFieldName": "metadata_storage_path", "targetFieldName": "id",
         "mappingFunction": {"name": "base64Encode"}},
        {"sourceFieldName": "metadata_storage_name", "targetFieldName": "title"},
        {"sourceFieldName": "metadata_storage_path", "targetFieldName": "source_type",          # the folder name
         "mappingFunction": {"name": "extractTokenAtPosition", "parameters": {"delimiter": "/", "position": 4}}},
        {"sourceFieldName": "metadata_storage_path", "targetFieldName": "source_path"},
        {"sourceFieldName": "metadata_storage_last_modified", "targetFieldName": "last_modified"},
    ],
}

QUESTION = "baggage belt"
CLIP_FILTER = "source_type eq 'clip'"


def base():
    return os.environ["SEARCH_ENDPOINT"].rstrip("/")


def headers():
    return {"api-key": os.environ["SEARCH_ADMIN_KEY"], "Content-Type": "application/json"}


def call(method, path, body=None, ok=(200, 201, 204)):
    r = requests.request(method, f"{base()}{path}{'&' if '?' in path else '?'}{API}", headers=headers(), json=body)
    if r.status_code not in ok:
        raise SystemExit(f"{method} {path}: {r.status_code} {r.text[:400]}")
    return r.json() if r.content else {}


def blob_files():
    """(blob name, local file) for the 96 documents: policy/... and maintenance/..."""
    out = []
    for kind in ("policy", "maintenance"):
        for f in sorted(SOURCES[kind]["path"].rglob("*")):
            if f.is_file():
                out.append((f"{kind}/{f.relative_to(SOURCES[kind]['path']).as_posix()}", f))
    return out


def upload(_=None):
    from azure.storage.blob import BlobServiceClient
    if os.environ.get("AZURE_STORAGE_CONNECTION_STRING"):
        svc = BlobServiceClient.from_connection_string(os.environ["AZURE_STORAGE_CONNECTION_STRING"])
    else:                                                # Microsoft Entra sign-in (Storage Blob Data Contributor)
        from azure.identity import DefaultAzureCredential
        svc = BlobServiceClient(os.environ["STORAGE_ACCOUNT_URL"], credential=DefaultAzureCredential())
    cont = svc.get_container_client(CONTAINER)
    if not cont.exists():
        cont.create_container()
    files = blob_files()
    for name, f in files:
        cont.upload_blob(name, f.read_bytes(), overwrite=True)
    print(f"uploaded {len(files)} files to {CONTAINER}")


def create(_=None):
    conn = os.environ.get("SEARCH_BLOB_CONNECTION") or os.environ["AZURE_STORAGE_CONNECTION_STRING"]
    call("PUT", f"/datasources/{DATA_SOURCE['name']}",
         {**DATA_SOURCE, "credentials": {"connectionString": conn}})
    call("PUT", f"/indexes/{INDEX}", {"name": INDEX, "fields": INDEX_FIELDS})
    call("PUT", f"/indexers/{INDEXER['name']}", INDEXER)          # a new indexer runs at once
    print("created", DATA_SOURCE["name"], INDEX, INDEXER["name"])


def facets():
    r = call("POST", f"/indexes/{INDEX}/docs/search",
             {"search": "*", "facets": ["source_type,count:10"], "top": 0, "count": True})
    return {"total": r["@odata.count"], "by_type": {f["value"]: f["count"] for f in r["@search.facets"]["source_type"]}}


def status(_=None):
    while True:
        s = call("GET", f"/indexers/{INDEXER['name']}/status")
        last = s.get("lastResult") or {}
        if last.get("status") not in (None, "inProgress"):
            break
        time.sleep(10)
    time.sleep(5)                                        # let the last batch become searchable
    keep = ("status", "errorMessage", "startTime", "endTime", "itemsProcessed", "itemsFailed",
            "initialTrackingState", "finalTrackingState")
    return {"indexer": INDEXER["name"], "status": s["status"],
            "lastResult": {k: last.get(k) for k in keep},
            "errors": last.get("errors", []), "warnings": last.get("warnings", []),
            "history": [{k: h.get(k) for k in ("status", "startTime", "endTime", "itemsProcessed", "itemsFailed")}
                        for h in s.get("executionHistory", [])],
            "facets": facets()}


def stats(_=None):
    st = call("GET", f"/indexes/{INDEX}/stats")
    svc = call("GET", "/servicestats")
    return {"index": INDEX, "documentCount": st["documentCount"], "storageSize": st["storageSize"],
            "vectorIndexSize": st.get("vectorIndexSize"),
            "storageQuota": svc["counters"]["storageSize"]["quota"],
            "indexesQuota": svc["counters"]["indexesCount"]["quota"],
            "indexersQuota": svc["counters"]["indexersCount"]["quota"],
            "dataSourcesQuota": svc["counters"]["dataSourcesCount"]["quota"],
            "facets": facets()}


def search(_=None):
    sel = "title,source_type,source_path,start_seconds"
    ask = {"search": QUESTION, "select": sel, "top": 10, "count": True}
    every = call("POST", f"/indexes/{INDEX}/docs/search", ask)
    clips = call("POST", f"/indexes/{INDEX}/docs/search", {**ask, "filter": CLIP_FILTER, "top": 3})
    rows = lambda r: [{**{k: d.get(k) for k in sel.split(",")}, "score": round(d["@search.score"], 4)}
                      for d in r["value"]]
    return {"question": QUESTION, "query_type": "simple (keyword, BM25)",
            "every_kind": {"count": every["@odata.count"], "top": rows(every)},
            "clip_filter": {"filter": CLIP_FILTER, "count": clips["@odata.count"], "top": rows(clips)}}


def cleanup(_=None):
    for path in (f"/indexers/{INDEXER['name']}", f"/datasources/{DATA_SOURCE['name']}", f"/indexes/{INDEX}"):
        call("DELETE", path, ok=(204, 404))
    print("deleted the indexer, the data source and the index (your container and files stay)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["upload", "create", "status", "stats", "search", "cleanup"])
    ap.add_argument("--save")
    a = ap.parse_args()
    out = globals()[a.step]()
    if a.save and out is not None:
        Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print("saved", a.save)
    elif out is not None:
        print(json.dumps(out, indent=1)[:2000])
