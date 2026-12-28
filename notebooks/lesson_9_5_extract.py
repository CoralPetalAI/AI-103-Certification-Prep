"""Lesson 9.5: read Nexa Air's claim packs in three layers (OCR, layout, fields) with Content Understanding, build a claim-form
analyzer with its own field schema, and check every extracted field in code before anyone pays.

Run it from the root of your fork, after Lesson 7.5's `defaults` (they map the analyzers' completion model to your
gpt-5.4-mini deployment). Lab 9.5 in Resources/ goes through it step by step. It starts with lesson_9_5_saved_results.py, which
puts our results in place for every file outside your sample of 30 forms and 40 receipts:

    python notebooks/lesson_9_5_extract.py layers PK-001 --only "read,layout" --save extract_run.json   # read, layout
    python notebooks/lesson_9_5_extract.py layers PK-001 --file receipt-1.pdf --only layout --save layout_receipt_run.json
    python notebooks/lesson_9_5_extract.py layers --path Datasets/samples/itemized-claim-sheet.pdf --only layout
    python notebooks/lesson_9_5_extract.py defaults --save defaults_run.json       # map the embedding model, once
    python notebooks/lesson_9_5_extract.py create --save create_run.json           # the two analyzers
    python notebooks/lesson_9_5_extract.py layers PK-001 --only fields --save fields_run.json   # the fields layer
    python notebooks/lesson_9_5_extract.py forms --save forms_run.json             # 240 forms
    python notebooks/lesson_9_5_extract.py receipts --save receipts_run.json       # the receipt analyzer, 300 receipts
    python notebooks/lesson_9_5_extract.py read --save read_run.json               # OCR text of 300 receipts
    python notebooks/lesson_9_5_extract.py cleanup                                 # deletes your two analyzers

layers: one claim form through prebuilt-read (words and lines), prebuilt-layout (paragraphs, tables, selection marks,
reading order, as markdown) and the claim-form analyzer (named, typed fields with a confidence and a source). --path reads
any other .pdf or .png file, like the sample form that generate_data.py draws, with its table and its tick boxes.
defaults: maps `prebuilt-analyzer-embedding` to your text-embedding-3-small deployment in the resource's Content
Understanding defaults. A custom document analyzer can't be created without it. Your other mappings stay.
create: the claim-form analyzer and the receipt analyzer, both on the prebuilt-document base and gpt-5.4-mini
(prebuilt-receipt supports full-size completion models only, so the receipts get a field schema of their own).
forms: every claim form through the analyzer, each field compared with the claim's own record in the data (bag_claims,
bag_reports, flights), typed PDFs and scanned forms apart. Fields under REVIEW_BELOW go to a person.
read: the OCR text of every receipt, the input of lesson_9_5_naive_extract.py. receipts: the receipt analyzer on every
receipt, then the checks in code (check_receipt) and the conversion to US dollars (to_usd).

You sign in with `az login`, no key in the code. With our results in place, all steps together cost less than a dollar at list
prices. Without them, every file goes to Azure, for five to seven dollars. Every result is kept in .cu_cache/, so a second run
doesn't pay for a file again. Keep that folder, forms_run.json and receipts_run.json: Project 3 reads them, and its starter
loads check_receipt, to_usd and PLANNING_RATES_USD from this file.
"""
import argparse
import base64
import csv
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from azure.identity import DefaultAzureCredential, get_bearer_token_provider

CU_API = "api-version=2025-11-01"
CLAIMS = Path("Datasets/documents/claims")
ANALYZER = "l95_claim_form"                       # analyzer ids take letters, digits, _ and . (no "-")
RECEIPT_ANALYZER = "l95_receipt"
EMBEDDING_DEPLOYMENT = "text-embedding-3-small"        # your deployment from Lesson 9.2
MIME = {".pdf": "application/pdf", ".png": "image/png"}
CACHE = Path(os.environ.get("CU_CACHE", ".cu_cache"))      # one saved result per analyzer and file
REVIEW_BELOW = 0.80                                    # fields under this confidence go to a person
PLANNING_RATES_USD = {"USD": 1.0, "EUR": 1.10, "GBP": 1.30}   # Nexa Air's planning rates (Lesson 6.4)

# ---- the claim-form analyzer: a field schema on the prebuilt-document base
CLAIM_FORM_SCHEMA = {
    "name": "NexaAirClaimForm",
    "fields": {
        "ClaimNumber": {"type": "string", "method": "extract",
                        "description": "The claim number, printed after 'Claim number', like BC26-00006"},
        "BagTag": {"type": "string", "method": "extract",
                   "description": "The bag tag number, like BT41860910; empty when the traveler left it blank"},
        "Flight": {"type": "string", "method": "extract",
                   "description": "The Nexa Air flight number from 'Flight and date', like Nexa Air 526"},
        "FlightDate": {"type": "date", "method": "extract", "description": "The date from 'Flight and date'"},
        "KindOfClaim": {"type": "string", "method": "classify", "enum": ["delayed", "damaged", "pilfered", "lost"],
                        "description": "The kind of claim the traveler ticked or wrote"},
        "Items": {"type": "array", "method": "extract", "description": "Every item claimed, with its price",
                  "items": {"type": "object", "properties": {
                      "Item": {"type": "string", "method": "extract", "description": "What the item is"},
                      "Price": {"type": "number", "method": "extract", "description": "Its price in US dollars"}}}},
        "AmountClaimed": {"type": "number", "method": "extract",
                          "description": "The amount claimed in US dollars"},
        "ReceiptsAttached": {"type": "number", "method": "extract", "description": "How many receipts are attached"},
        "BankDetailsPresent": {"type": "boolean", "method": "generate",
                               "description": "True when a bank account for payment is given, false when it's blank"},
    },
}
CONFIG = {"returnDetails": True, "enableOcr": True, "enableLayout": True,
          "estimateFieldSourceAndConfidence": True}      # confidence and grounding: opt in
ANALYZER_BODY = {"description": "Nexa Air baggage claim form (Lesson 9.5)", "baseAnalyzerId": "prebuilt-document",
                 "models": {"completion": "gpt-5.4-mini"}, "config": CONFIG, "fieldSchema": CLAIM_FORM_SCHEMA}

# ---- the receipt analyzer: prebuilt-receipt's fields, on gpt-5.4-mini (no dates: the shops don't print one)
RECEIPT_SCHEMA = {
    "name": "NexaAirReceipt",
    "fields": {
        "MerchantName": {"type": "string", "method": "extract", "description": "The shop's name, printed at the top"},
        "CurrencyCode": {"type": "string", "method": "classify", "enum": ["USD", "EUR", "GBP", "other"],
                         "description": "The currency the prices are in: $ or USD, EUR or euro sign, GBP or pound sign"},
        "LineItems": {"type": "array", "method": "extract", "description": "Every line bought, as printed",
                      "items": {"type": "object", "properties": {
                          "Description": {"type": "string", "method": "extract", "description": "What was bought"},
                          "Quantity": {"type": "number", "method": "extract", "description": "How many, from '2 x'"},
                          "UnitPrice": {"type": "number", "method": "extract",
                                        "description": "The price printed on the line, for one item"}}}},
        "SubtotalAmount": {"type": "number", "method": "extract", "description": "The amount after SUBTOTAL"},
        "TotalTaxAmount": {"type": "number", "method": "extract",
                           "description": "The amount after TAX; empty when the receipt says VAT included"},
        "TotalAmount": {"type": "number", "method": "extract",
                        "description": "The amount after TOTAL, printed or handwritten, exactly as written; never computed"},
    },
}
RECEIPT_BODY = {"description": "Nexa Air claim receipt (Lesson 9.5)", "baseAnalyzerId": "prebuilt-document",
                "models": {"completion": "gpt-5.4-mini"}, "config": CONFIG, "fieldSchema": RECEIPT_SCHEMA}

CREDENTIAL = DefaultAzureCredential(process_timeout=60)     # give a slow `az` a minute, not ten seconds
TOKEN = get_bearer_token_provider(CREDENTIAL, "https://cognitiveservices.azure.com/.default")   # keeps the token until it's close to expiring


def headers():
    return {"Authorization": f"Bearer {TOKEN()}", "Content-Type": "application/json"}


def endpoint():
    return os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/api/projects/")[0] + "/contentunderstanding"


def analyze(analyzer, path, tries=6):
    """One file, inline, through one analyzer; waits for the result. Retries when the service is throttled.
    Each result is kept in CU_CACHE (default .cu_cache/), so a rerun after a stop doesn't pay for a file twice."""
    path = Path(path)
    cached = CACHE / analyzer / f"{path.parent.name}_{path.name}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    body = {"inputs": [{"data": base64.b64encode(path.read_bytes()).decode(), "mimeType": MIME[path.suffix]}]}
    s = {}
    for attempt in range(tries):
        try:
            r = requests.post(f"{endpoint()}/analyzers/{analyzer}:analyze?{CU_API}", headers=headers(), json=body,
                              timeout=120)
        except requests.RequestException:                              # the connection dropped: wait, send again
            time.sleep(20)
            continue
        if r.status_code in (408, 429) or r.status_code >= 500:         # timed out, throttled or busy: wait, send again
            time.sleep(int(r.headers.get("retry-after", "20") or 20) + 5)
            continue
        r.raise_for_status()
        op = r.headers["Operation-Location"]
        while True:
            time.sleep(3)
            try:
                g = requests.get(op, headers=headers(), timeout=60)
            except requests.RequestException:
                continue
            if g.status_code in (408, 429) or g.status_code >= 500:   # throttled while polling: wait, poll again
                time.sleep(int(g.headers.get("retry-after", "10") or 10))
                continue
            s = g.json()
            if s.get("status") not in ("Running", "NotStarted"):
                break
        if s.get("status") == "Succeeded":
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_text(json.dumps(s), encoding="utf-8")
            return s
        time.sleep(15 * (attempt + 1))
    return s


def value(f):
    """A field's typed value (CU returns valueString, valueNumber, valueDate, valueBoolean, valueArray, valueObject)."""
    if not f:
        return None
    if f.get("type") == "array":
        return [value(x) for x in f.get("valueArray", [])]
    if f.get("type") == "object":
        return {k: value(v) for k, v in (f.get("valueObject") or {}).items()}
    for k in ("valueString", "valueNumber", "valueInteger", "valueDate", "valueBoolean", "valueTime"):
        if k in f:
            return f[k]
    return None


def fields_of(result):
    c = result["result"]["contents"][0]
    return {k: {"value": value(f), "confidence": f.get("confidence"), "source": f.get("source")}
            for k, f in (c.get("fields") or {}).items()}


def form_file(pack):
    return next(p for p in (CLAIMS / pack / "form.pdf", CLAIMS / pack / "form.png") if p.exists())


# ---- layers: one form, three layers
MARKS = {"☒": "selected", "☐": "cleared"}                 # a tick box comes back as one of these two words


def table_rows(table):
    """A table as rows of text, from its cells."""
    rows = [[""] * table["columnCount"] for _ in range(table["rowCount"])]
    for cell in table["cells"]:
        rows[cell["rowIndex"]][cell["columnIndex"]] = cell.get("content", "")
    return rows


def marks_of(page):
    """The page's selection marks in reading order, each with the word printed after it."""
    words = page.get("words", [])
    after = [w.get("content") for w in words[1:]] + [None]
    return [{"state": MARKS[w["content"]], "label": label, "confidence": w.get("confidence")}
            for w, label in zip(words, after) if w.get("content") in MARKS]


def layers(pack, only=("read", "layout", "fields"), file=None, document=None):
    if document:                                                        # any other document (--path)
        path = Path(document)
        out = {"file": path.as_posix()}
    else:
        path = CLAIMS / pack / file if file else form_file(pack)        # the form, or one file of the pack (--file)
        out = {"pack": pack, "file": path.name}
    for layer, analyzer in (("read", "prebuilt-read"), ("layout", "prebuilt-layout"), ("fields", ANALYZER)):
        if layer not in only:
            continue
        started = time.perf_counter()
        s = analyze(analyzer, path)
        c = s["result"]["contents"][0]
        page = (c.get("pages") or [{}])[0]
        marks = marks_of(page)
        out[layer] = {"analyzer": analyzer, "status": s["status"], "markdown": c.get("markdown"),
                      "words": len(page.get("words", [])), "lines": len(page.get("lines", [])),
                      "paragraphs": len(c.get("paragraphs", [])), "tables": len(c.get("tables", [])),
                      "table_shapes": [[t.get("rowCount"), t.get("columnCount")] for t in c.get("tables", [])],
                      "selection_marks": len(marks),
                      "low_confidence_words": [{"word": w.get("content"), "confidence": w.get("confidence")}
                                               for w in page.get("words", []) if w.get("confidence", 1) < REVIEW_BELOW],
                      "fields": fields_of(s) if layer == "fields" else None, "usage": s.get("usage")}
        if document:                                    # what the claim packs don't have: a table's rows, tick boxes
            out[layer].update(table_rows=[table_rows(t) for t in c.get("tables", [])], marks=marks,
                              seconds=round(time.perf_counter() - started, 1))      # about 0 for a cached result
    return out


# ---- the one-time mapping, then create and cleanup the two analyzers
def defaults(_=None):
    """Map the embedding alias in the resource's defaults (PATCH merges: your other mappings stay)."""
    url = f"{endpoint()}/defaults?{CU_API}"
    before = requests.get(url, headers=headers()).json()
    body = {"modelDeployments": {"prebuilt-analyzer-embedding": EMBEDDING_DEPLOYMENT}}
    r = requests.patch(url, headers={**headers(), "Content-Type": "application/merge-patch+json"}, json=body)
    r.raise_for_status()
    return {"request": {"method": "PATCH", "path": "/contentunderstanding/defaults", "body": body},
            "status": r.status_code, "before": before, "after": requests.get(url, headers=headers()).json()}


def create_one(analyzer, body):
    url = f"{endpoint()}/analyzers/{analyzer}?{CU_API}"
    r = requests.put(url, headers=headers(), json=body)
    r.raise_for_status()
    while True:
        time.sleep(3)
        a = requests.get(url, headers=headers()).json()
        if a.get("status") not in ("creating", "Creating", "NotStarted", "Running"):
            return {"analyzerId": a.get("analyzerId"), "status": a.get("status"),
                    "baseAnalyzerId": a.get("baseAnalyzerId"), "models": a.get("models"),
                    "fields": list((a.get("fieldSchema") or {}).get("fields", {}))}


def create(_=None):
    return {"analyzers": [create_one(ANALYZER, ANALYZER_BODY), create_one(RECEIPT_ANALYZER, RECEIPT_BODY)]}


def cleanup(_=None):
    return {"deleted": [{"analyzer": a, "status": requests.delete(f"{endpoint()}/analyzers/{a}?{CU_API}",
                                                                   headers=headers()).status_code}
                        for a in (ANALYZER, RECEIPT_ANALYZER)]}


# ---- forms: every claim form, each field against the claim's own record
def records():
    """The claim's own record: bag_claims (claim, bag tag, amount, receipts, bank), its report's flight."""
    flights = {r["flight_id"]: r for r in csv.DictReader(open("Datasets/flights.csv", encoding="utf-8"))}
    reports = {r["report_id"]: r for r in csv.DictReader(open("Datasets/bag_reports.csv", encoding="utf-8"))}
    out = {}
    for c in csv.DictReader(open("Datasets/bag_claims.csv", encoding="utf-8")):
        if c["pack_id"]:
            rep = reports.get(c["report_id"])
            fl = flights.get(rep["flight_id"]) if rep else None
            out[c["pack_id"]] = {"ClaimNumber": c["claim_id"], "BagTag": c["bag_tag"],
                                 "Flight": fl["flight_number"] if fl else "", "FlightDate": fl["flight_date"] if fl else "",
                                 "KindOfClaim": rep["kind"] if rep else "delayed",
                                 "AmountClaimed": float(c["claimed_usd"]), "ReceiptsAttached": int(c["receipts"]),
                                 "BankDetailsPresent": c["has_bank_details"] == "true"}
    return out


def same(field, got, want):
    if field == "Flight":
        return re.sub(r"\D", "", str(got or "")) == str(want)
    if field in ("AmountClaimed", "ReceiptsAttached"):
        return got is not None and abs(float(got) - float(want)) < 0.005
    if field == "BagTag":
        return (got or "").replace(" ", "") == want
    return got == want


def forms(_=None, workers=3):
    packs = sorted(p.name for p in CLAIMS.iterdir() if p.is_dir())
    rec = records()

    def run(pack):
        path = form_file(pack)
        s = analyze(ANALYZER, path)
        f = fields_of(s) if s.get("status") == "Succeeded" else {}
        rows = {k: {"value": f.get(k, {}).get("value"), "confidence": f.get(k, {}).get("confidence"),
                    "right": same(k, f.get(k, {}).get("value"), want)} for k, want in rec[pack].items()}
        return {"pack": pack, "format": path.suffix[1:], "status": s.get("status"), "fields": rows,
                "items": f.get("Items", {}).get("value"), "usage": s.get("usage")}

    with ThreadPoolExecutor(workers) as ex:
        out = list(ex.map(run, packs))
    review = [(o["pack"], k) for o in out for k, r in o["fields"].items()
              if r["confidence"] is not None and r["confidence"] < REVIEW_BELOW]
    return {"analyzer": ANALYZER, "review_below": REVIEW_BELOW, "forms": out,
            "review": [{"pack": p, "field": k} for p, k in review]}


# ---- receipts: OCR text for the naive extractor, and our own receipt analyzer for the pipeline
def receipt_files():
    return sorted(p for p in CLAIMS.glob("PK-*/receipt-*.*"))


def read(_=None, workers=6):
    def run(p):
        s = analyze("prebuilt-read", p)
        c = s["result"]["contents"][0] if s.get("status") == "Succeeded" else {}
        return {"id": f"{p.parent.name}/{p.stem}", "format": p.suffix[1:], "status": s.get("status"),
                "markdown": c.get("markdown"), "usage": s.get("usage")}
    with ThreadPoolExecutor(workers) as ex:
        return {"analyzer": "prebuilt-read", "receipts": list(ex.map(run, receipt_files()))}


def to_usd(amount, currency):
    """A total in US dollars at Nexa Air's planning rates; the caller keeps the original amount and currency."""
    return round(amount * PLANNING_RATES_USD[currency], 2)


MONEY_FIELDS = ("CurrencyCode", "TotalAmount", "TotalTaxAmount")    # the fields a payment uses


def check_receipt(f, min_confidence=REVIEW_BELOW):
    """The checks in code before a receipt counts toward a payment. Returns the reasons it goes to a person."""
    reasons = []
    amount, cur = (f.get("TotalAmount") or {}).get("value"), (f.get("CurrencyCode") or {}).get("value")
    if amount is None:
        reasons.append("no total")
    if cur not in PLANNING_RATES_USD:
        reasons.append(f"currency {cur!r}")
    lines = (f.get("LineItems") or {}).get("value") or []
    lines_sum = sum((x.get("Quantity") or 0) * (x.get("UnitPrice") or 0) for x in lines)
    tax = (f.get("TotalTaxAmount") or {}).get("value") or 0
    if amount is not None and abs(lines_sum + tax - amount) > 0.01:
        reasons.append("lines don't add up")
    low = [k for k in MONEY_FIELDS if (f.get(k) or {}).get("confidence") is not None
           and f[k]["confidence"] < min_confidence]
    if low:
        reasons.append("low confidence: " + ", ".join(low))
    return reasons


def receipts(_=None, workers=3):
    """The receipt analyzer on every receipt; a receipt that passes every check is paid in US dollars."""
    def run(p):
        s = analyze(RECEIPT_ANALYZER, p)
        f = fields_of(s) if s.get("status") == "Succeeded" else {}
        reasons = check_receipt(f) if f else ["not analyzed"]
        amount, cur = (f.get("TotalAmount") or {}).get("value"), (f.get("CurrencyCode") or {}).get("value")
        return {"id": f"{p.parent.name}/{p.stem}", "format": p.suffix[1:], "status": s.get("status"),
                "total": amount, "currency": cur, "total_usd": None if reasons else to_usd(amount, cur),
                "to_person": reasons, "fields": f, "usage": s.get("usage")}
    with ThreadPoolExecutor(workers) as ex:
        return {"analyzer": RECEIPT_ANALYZER, "review_below": REVIEW_BELOW, "receipts": list(ex.map(run, receipt_files()))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["layers", "defaults", "create", "forms", "read", "receipts", "cleanup"])
    ap.add_argument("pack", nargs="?", default="PK-001")
    ap.add_argument("--save")
    ap.add_argument("--only", default="read,layout,fields", help="layers: which of read, layout, fields")
    ap.add_argument("--file", help="layers: one file of the pack (e.g. receipt-1.pdf) instead of the form")
    ap.add_argument("--path", help="layers: any .pdf or .png file, e.g. Datasets/samples/itemized-claim-sheet.pdf")
    a = ap.parse_args()
    out = {"layers": lambda: layers(a.pack, a.only.split(","), a.file, a.path), "defaults": defaults, "create": create,
           "forms": forms, "read": read, "receipts": receipts, "cleanup": cleanup}[a.step]()
    text = json.dumps(out, indent=1, ensure_ascii=False)
    if a.save:
        Path(a.save).write_text(text + "\n", encoding="utf-8")
        print(f"saved {a.save}")
    else:
        print(text[:4000])
