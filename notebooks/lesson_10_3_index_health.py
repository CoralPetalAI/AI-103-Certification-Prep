"""Lesson 10.3: check index health on your own Free search service: a check copy of your operations index, built from
your Lab 9.1 container; its indexer's status; index and service statistics; a locked document on purpose (a
password-protected copy of one May fare policy part, both ways); and the freshness check: every file in the source
container against the documents in the index.

Run it from the root of your fork. Lab 10.3 in Resources/ goes through it step by step. You need Lab 9.1's container
(the 96 policy and maintenance documents; the ingest script's cleanup keeps them), not its index, and four variables:

    SEARCH_ENDPOINT          https://<your-search-service>.search.windows.net
    SEARCH_ADMIN_KEY         the admin key of that service
    STORAGE_ACCOUNT_URL      https://<your-storage>.blob.core.windows.net (your uploads sign in with `az login`)
    SEARCH_BLOB_CONNECTION   how the data source connects to the container: a SAS that can only read and list

(AZURE_STORAGE_CONNECTION_STRING works in place of the last two, on an account that still has its keys on.)

    python notebooks/lesson_10_3_index_health.py build                   # the l10 check copy, runs once
    python notebooks/lesson_10_3_index_health.py status                  # its indexer, its last run
    python notebooks/lesson_10_3_index_health.py stats                   # the l10 check copy (--index nexa-ops: Lab 9.1's)
    # ... your baseline: lesson_10_3_relevance_check.py run, before you lock anything ...
    python notebooks/lesson_10_3_index_health.py reproduce               # one locked PDF, run again
    python notebooks/lesson_10_3_index_health.py reproduce --strict      # a second one, counted as failed
    python notebooks/lesson_10_3_index_health.py freshness
    # ... lesson_10_3_relevance_check.py run again, then compare ...
    python notebooks/lesson_10_3_index_health.py cleanup                 # l10 objects and copies only

Run cleanup in the same session: your Lab 9.1 indexer, if you kept it, reads this container once a day, and cleanup
also takes back any l10 copy it indexed. `copies` lists what's still there; `remove_copies` takes back only the copies.
The l10 objects (one data source, one index, one indexer) fit beside Lab 9.1's in the Free tier's three of each.
`--save <file>` adds a step's output to a JSON file.
"""
import argparse
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path

import requests

API = "api-version=2026-10-01"
CONTAINER = "m9-search-content"                      # Lesson 9.1's container
SOURCE_PART = Path("Datasets/documents/policy/fare-policy-2027-05/part-01.pdf")
PROTECTED_FOLDER = "l10/fare-policy-2027-05"           # your copies go here, apart from Lesson 9.1's
COPIES = [f"{PROTECTED_FOLDER}/part-01.pdf", f"{PROTECTED_FOLDER}/part-02.pdf"]     # all that this script uploads
INDEX, DATA_SOURCE, INDEXER = "l10-ops-check", "l10-ops-blob", "l10-ops-docs"
OPS_INDEX = "nexa-ops"                               # Lesson 9.1's index: its cleanup may have removed it

FIELDS = [                                            # the same schema as Lesson 9.1's operations index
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
INDEXER_DEF = {
    "name": INDEXER, "dataSourceName": DATA_SOURCE, "targetIndexName": INDEX,   # no schedule: it runs when you ask
    "parameters": {"maxFailedItems": 20, "maxFailedItemsPerBatch": 20,         # a run can succeed with errors
                   "configuration": {"dataToExtract": "contentAndMetadata", "parsingMode": "default"}},
    "fieldMappings": [
        {"sourceFieldName": "metadata_storage_path", "targetFieldName": "id",
         "mappingFunction": {"name": "base64Encode"}},
        {"sourceFieldName": "metadata_storage_name", "targetFieldName": "title"},
        {"sourceFieldName": "metadata_storage_path", "targetFieldName": "source_type",
         "mappingFunction": {"name": "extractTokenAtPosition", "parameters": {"delimiter": "/", "position": 4}}},
        {"sourceFieldName": "metadata_storage_path", "targetFieldName": "source_path"},
        {"sourceFieldName": "metadata_storage_last_modified", "targetFieldName": "last_modified"},
    ],
}


def call(method, path, body=None, ok=(200, 201, 202, 204)):
    r = requests.request(method, f"{os.environ['SEARCH_ENDPOINT'].rstrip('/')}{path}?{API}", json=body,
                         headers={"api-key": os.environ["SEARCH_ADMIN_KEY"], "Content-Type": "application/json"})
    if r.status_code not in ok:
        raise SystemExit(f"{method} {path}: {r.status_code} {r.text[:400]}")
    return r.json() if r.content else {}


# ---- index statistics and service statistics (collected periodically, not in real time)
def stats(index):
    st = call("GET", f"/indexes/{index}/stats")
    c = call("GET", "/servicestats")["counters"]
    return {"index": index, "documentCount": st["documentCount"], "storageSize": st["storageSize"],
            "vectorIndexSize": st.get("vectorIndexSize"),
            "service": {k: {"usage": c[k]["usage"], "quota": c[k].get("quota")}
                        for k in ("indexesCount", "indexersCount", "dataSourcesCount", "storageSize", "documentCount")}}


# ---- Get Indexer Status: the indexer's own status, then each run's
def status(indexer=INDEXER, after=None):
    while True:
        s = call("GET", f"/indexers/{indexer}/status")
        last = s.get("lastResult") or {}
        if last.get("status") not in (None, "inProgress") and last.get("startTime") != after:
            break
        time.sleep(10)
    errs = [{"key": e.get("key"), "errorMessage": e.get("errorMessage"), "details": e.get("details")}
            for e in last.get("errors", [])]
    warns = [{"key": w.get("key"), "message": w.get("message"), "details": w.get("details")}
             for w in last.get("warnings", [])]
    return {"indexer": indexer, "status": s["status"],
            "lastResult": {k: last.get(k) for k in ("status", "errorMessage", "startTime", "endTime",
                                                     "itemsProcessed", "itemsFailed")},
            "errors": errs, "warnings": warns,
            "history": [{k: h.get(k) for k in ("status", "startTime", "itemsProcessed", "itemsFailed")}
                        for h in s.get("executionHistory", [])]}


def build():
    conn = os.environ.get("SEARCH_BLOB_CONNECTION") or os.environ["AZURE_STORAGE_CONNECTION_STRING"]   # as in 9.1
    call("PUT", f"/datasources/{DATA_SOURCE}", {"name": DATA_SOURCE, "type": "azureblob",
         "credentials": {"connectionString": conn}, "container": {"name": CONTAINER}})
    call("PUT", f"/indexes/{INDEX}", {"name": INDEX, "fields": FIELDS})
    call("PUT", f"/indexers/{INDEXER}", INDEXER_DEF)            # a new indexer runs at once
    return status()


# ---- a password-protected copy of one fare policy part: same lines, locked with a password nobody keeps
def pdf_lines(path):
    raw = path.read_bytes()
    unescape = lambda m: bytes([int(m.group(1), 8)]) if m.group(1)[:1].isdigit() else m.group(1)
    return [re.sub(rb"\\([0-7]{1,3}|.)", unescape, s).decode("latin-1")
            for s in re.findall(rb"\(((?:\\.|[^\\)])*)\)\s*Tj", raw)]


def protected_copy(src=SOURCE_PART, dst=None):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.pdfencrypt import StandardEncryption
    from reportlab.pdfgen import canvas
    lock = StandardEncryption(secrets.token_urlsafe(12), ownerPassword=secrets.token_urlsafe(12), strength=128)
    dst = dst or Path(tempfile.mkdtemp()) / src.name           # a local copy outside your fork
    c = canvas.Canvas(str(dst), pagesize=letter, encrypt=lock)
    y = letter[1] - 72
    for line in pdf_lines(src):
        c.setFont("Helvetica", 10)
        c.drawString(72, y, line)
        y -= 16
    c.save()
    return dst


def blob_service():
    from azure.storage.blob import BlobServiceClient
    if os.environ.get("AZURE_STORAGE_CONNECTION_STRING"):                       # as in Lesson 9.1
        return BlobServiceClient.from_connection_string(os.environ["AZURE_STORAGE_CONNECTION_STRING"])
    from azure.identity import DefaultAzureCredential
    return BlobServiceClient(os.environ["STORAGE_ACCOUNT_URL"], credential=DefaultAzureCredential())


def run_now(tries=10):
    """Run Indexer: 202 = accepted, not finished. Our Free service answered 429 to a second on-demand run within
    180 seconds."""
    for _ in range(tries):
        r = requests.post(f"{os.environ['SEARCH_ENDPOINT'].rstrip('/')}/indexers/{INDEXER}/run?{API}",
                          headers={"api-key": os.environ["SEARCH_ADMIN_KEY"]})
        if r.status_code == 202:
            return
        if r.status_code != 429:
            raise SystemExit(f"run: {r.status_code} {r.text[:300]}")
        time.sleep(30)
    raise SystemExit("run: still throttled")


def reproduce(strict=False):
    """Lock one fare policy part, upload it, run the indexer. --strict first tells the indexer to count a document
    it can't open as a failed item (failOnUnprocessableDocument), and locks a second part."""
    blob = COPIES[1] if strict else COPIES[0]
    if strict:
        conf = INDEXER_DEF["parameters"]["configuration"]
        call("PUT", f"/indexers/{INDEXER}", {**INDEXER_DEF, "parameters": {**INDEXER_DEF["parameters"],
             "configuration": {**conf, "failOnUnprocessableDocument": True}}})
        time.sleep(30)                                           # let any run the update started finish
        status()
    before = (call("GET", f"/indexers/{INDEXER}/status").get("lastResult") or {}).get("startTime")
    f = protected_copy(SOURCE_PART.with_name(Path(blob).name))
    blob_service().get_blob_client(CONTAINER, blob).upload_blob(f.read_bytes(), overwrite=True)
    run_now()
    return {"uploaded": blob, "failOnUnprocessableDocument": strict, **status(after=before)}


# ---- freshness: every file in the source against the documents in the index
def freshness(index=INDEX):
    source = sorted(b.name for b in blob_service().get_container_client(CONTAINER).list_blobs())
    got = call("POST", f"/indexes/{index}/docs/search", {"search": "*", "select": "source_path,content", "top": 1000,
                                                          "count": True})
    indexed = {d["source_path"].split(f"/{CONTAINER}/", 1)[1]: (d.get("content") or "").strip() for d in got["value"]}
    no_text = [n for n, text in indexed.items() if not text]
    return {"index": index, "source_files": len(source), "index_documents": got["@odata.count"],
            "missing_from_index": [n for n in source if n not in indexed],
            "indexed_without_text": {ext: sorted(n for n in no_text if n.endswith(ext)) for ext in (".pdf", ".png")}}


# ---- cleanup: the l10 objects, and the locked copies by exact name (any other file or document stays)
def copies():
    """The locked copies still in your container, and any that Lesson 9.1's daily indexer put in its own index."""
    cont = blob_service().get_container_client(CONTAINER)
    folder = sorted(b.name for b in cont.list_blobs(name_starts_with=PROTECTED_FOLDER))
    hit = call("POST", f"/indexes/{OPS_INDEX}/docs/search", {"search": "*", "filter": "source_type eq 'l10'",
                                                              "select": "id,source_path"}, ok=(200, 404))
    docs = [(d["id"], d["source_path"].split(f"/{CONTAINER}/", 1)[1]) for d in hit.get("value", [])]   # 404: no index
    return {"in_container": [n for n in folder if n in COPIES], "other_files": [n for n in folder if n not in COPIES],
            "in_nexa_ops": [{"id": i, "blob": n} for i, n in docs if n in COPIES]}


def remove_copies():
    found = copies()
    cont = blob_service().get_container_client(CONTAINER)
    for name in found["in_container"]:              # the files first, so the daily indexer can't read them again
        cont.delete_blob(name)
    if found["in_nexa_ops"]:
        call("POST", f"/indexes/{OPS_INDEX}/docs/index", {"value": [
            {"@search.action": "delete", "id": d["id"]} for d in found["in_nexa_ops"]]}, ok=(200, 207))
    return {"deleted_from_container": found["in_container"], "left_alone": found["other_files"],
            "deleted_from_nexa_ops": [d["blob"] for d in found["in_nexa_ops"]]}


def cleanup():
    for path in (f"/indexers/{INDEXER}", f"/datasources/{DATA_SOURCE}", f"/indexes/{INDEX}"):
        call("DELETE", path, ok=(204, 404))
    return {"deleted": [INDEXER, DATA_SOURCE, INDEX], **remove_copies()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["stats", "build", "status", "reproduce", "freshness", "copies", "remove_copies",
                                     "cleanup"])
    ap.add_argument("--index", default=INDEX)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--save")
    a = ap.parse_args()
    out = (stats(a.index) if a.step == "stats" else freshness(a.index) if a.step == "freshness"
           else reproduce(a.strict) if a.step == "reproduce"
           else {"build": build, "status": status, "copies": copies, "remove_copies": remove_copies,
                 "cleanup": cleanup}[a.step]())
    if a.save:                                               # one file, one key per step
        p = Path(a.save)
        saved = json.loads(p.read_text()) if p.exists() else {}
        key = f"stats_{a.index}" if a.step == "stats" else a.step + ("_strict" if a.strict else "")
        saved[key] = out
        p.write_text(json.dumps(saved, indent=1) + "\n")
    print(json.dumps(out, indent=1))
