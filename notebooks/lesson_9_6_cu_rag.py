"""Lesson 9.6: Content Understanding analyzers for agents and RAG. Turn Nexa Air's baggage policy into clean markdown for
retrieval (prebuilt-documentSearch), build a claim-pack analyzer that classifies each file of a pack and routes it to the
analyzer built for it (the two analyzers of Lesson 9.5), merge the files into one grounded claim, and hand that claim and the
policy to an agent that drafts a claim note a person can check.

Run it from the root of your fork, after Lab 9.5: the embedding mapping and the analyzers l95_claim_form and l95_receipt must
exist. Lab 9.6 in Resources/ goes through it step by step:

    python notebooks/lesson_9_6_cu_rag.py rag --save cu_rag_run.json          # plain text, markdown, chunks, vectors
    python notebooks/lesson_9_6_cu_rag.py pack PK-001 --save pack_run.json    # document search on one claim pack
    python notebooks/lesson_9_6_cu_rag.py create --save claim_pack_run.json   # the claim-pack analyzer
    python notebooks/lesson_9_6_cu_rag.py claims --save cu_claims_run.json    # ten packs, merged and checked
    python notebooks/lesson_9_6_cu_rag.py agent PK-001 --save claim_note_run.json  # a claim note, and its trace
    python notebooks/lesson_9_6_cu_rag.py cleanup                             # deletes your claim-pack analyzer

rag: the baggage policy through prebuilt-read (plain text) and prebuilt-documentSearch (markdown with headings, sections and
marked page headers, plus a one-paragraph summary), and what each one gives a RAG pipeline, counted in code (structure). Then
the markdown is cut at its headings, each chunk with its heading path, page numbers and source, and embedded with
text-embedding-3-small. lesson_9_6_push_chunks.py puts these chunks into your operations index.
create: one analyzer that classifies a file (claim form, receipt, other) and routes it to l95_claim_form or l95_receipt.
claims: each file of a pack in its own analyze call, then merged into one claim in code (merge). Every field with a
single value keeps its confidence and its grounding: the file, the page and the region it came from. The list Items keeps its
values only.

You sign in with `az login`, no key in the code. Every analyze result and the agent's answer are kept in .cu_cache/, so a
second run doesn't pay again. All steps together cost less than half a dollar at list prices.
"""
import argparse
import asyncio
import base64
import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from azure.identity import DefaultAzureCredential, get_bearer_token_provider

CU_API = "api-version=2025-11-01"
POLICY = Path("Datasets/documents/policy/baggage-policy.pdf")
CLAIMS = Path("Datasets/documents/claims")
PACKS = [f"PK-{n:03d}" for n in range(1, 11)]                           # the first ten claim packs
CLAIM_PACK = "l96_claim_pack"
MODEL, EMBEDDING = "gpt-5.4-mini", "text-embedding-3-small"
MIME = {".pdf": "application/pdf", ".png": "image/png"}
CACHE = Path(os.environ.get("CU_CACHE", ".cu_cache"))
REVIEW_BELOW = 0.80                                                    # as in Lesson 9.5

# ---- the claim-pack analyzer: classify each file, then route it to the analyzer built for it
CLAIM_PACK_ANALYZER = {
    "description": "Nexa Air claim pack: classify each file and route it (Lesson 9.6)",
    "baseAnalyzerId": "prebuilt-document",
    "models": {"completion": MODEL},
    "config": {"returnDetails": True, "enableSegment": False,      # one file = one document: classify it whole
               "contentCategories": {
                   "claim_form": {"description": "A Nexa Air baggage claim form: claim number, bag tag, flight, "
                                                "the items claimed, bank details", "analyzerId": "l95_claim_form"},
                   "receipt": {"description": "A shop receipt: the shop's name, the lines bought, a subtotal, tax "
                                             "or VAT, and a total", "analyzerId": "l95_receipt"},
                   "other": {"description": "Anything else, such as a photo, a letter or a boarding pass"}}}}
FORM_FIELDS = ("ClaimNumber", "BagTag", "Flight", "FlightDate", "KindOfClaim", "Items", "AmountClaimed",
               "ReceiptsAttached", "BankDetailsPresent")
RECEIPT_FIELDS = ("MerchantName", "CurrencyCode", "TotalAmount")

CREDENTIAL = DefaultAzureCredential(process_timeout=60)     # give a slow `az` a minute, not ten seconds
TOKEN = get_bearer_token_provider(CREDENTIAL, "https://cognitiveservices.azure.com/.default")   # keeps the token until it's close to expiring


def headers():
    return {"Authorization": f"Bearer {TOKEN()}", "Content-Type": "application/json"}


def endpoint():
    return os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/api/projects/")[0] + "/contentunderstanding"


def analyze(analyzer, path, tries=6):
    """One file, inline, through one analyzer (Lesson 9.5's call, with its retries and its cache)."""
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
        except requests.RequestException:
            time.sleep(20)
            continue
        if r.status_code in (408, 429) or r.status_code >= 500:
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
            if g.status_code in (408, 429) or g.status_code >= 500:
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


def grounding(source):
    """'D(page,x1,y1,...,x4,y4)' -> the page and the region (a polygon on that page); several regions split by ';'."""
    out = []
    for m in re.finditer(r"D\((\d+),([^)]*)\)", source or ""):
        out.append({"page": int(m[1]), "region": [round(float(x), 4) for x in m[2].split(",")]})
    return out


# ---- rag: plain text against markdown, then the chunks for the index
def embed(texts):
    """text-embedding-3-small (your deployment from Lesson 9.2): one 1,536-number vector per text, and the tokens."""
    base = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/api/projects/")[0]
    r = requests.post(f"{base}/openai/v1/embeddings", headers=headers(), json={"model": EMBEDDING, "input": texts},
                      timeout=60)
    r.raise_for_status()
    out = r.json()
    return [d["embedding"] for d in out["data"]], out["usage"]["total_tokens"]


def structure(content):
    """What a RAG pipeline can see in one analyzer's output: headings by level, sections, marked page headers."""
    md, roles = content["markdown"], [p.get("role") for p in content.get("paragraphs", [])]
    levels = [len(m[1]) for m in re.finditer(r"^(#+) ", md, re.M)]
    return {"paragraphs": len(roles), "headings": len(levels), "by_level": {f"h{n}": levels.count(n) for n in (1, 2, 3)},
            "sections": len(content.get("sections", [])), "page_headers_marked": md.count("<!-- PageHeader:"),
            "page_header_lines_in_text": len(re.findall(r"^nexa air$", md, re.M))}


def chunks_of(content, source):
    """The markdown cut at its headings: each chunk is one section, titled with its heading path, with its page
    numbers (from the pages' spans) and its source. Page-header comments are dropped, and a heading with no text of
    its own (its sections follow) adds only its name to the path."""
    md, pages = content["markdown"], content.get("pages", [])
    heads = list(re.finditer(r"^(#{1,3}) (.+)$", md, re.M))
    path, out = {}, []
    for i, h in enumerate(heads):
        a, b = h.start(), heads[i + 1].start() if i + 1 < len(heads) else len(md)
        level = len(h[1])
        path = {k: v for k, v in path.items() if k < level} | {level: h[2].strip()}
        text = re.sub(r"<!-- PageHeader:.*?-->\s*", "", md[a:b]).strip()
        if text == h[0].strip():
            continue
        on = sorted({p["pageNumber"] for p in pages for s in p.get("spans", [])
                     if s["offset"] < b and s["offset"] + s["length"] > a})
        out.append({"id": f"{source.stem}-{len(out) + 1:02d}", "title": " > ".join(path[k] for k in sorted(path)),
                    "content": text, "source_type": "policy", "source_path": str(source), "pages": on})
    return out


def rag(_=None):
    plain = analyze("prebuilt-read", POLICY)
    found = analyze("prebuilt-documentSearch", POLICY)
    p, doc = plain["result"]["contents"][0], found["result"]["contents"][0]
    summary = (doc.get("fields") or {}).get("Summary") or {}
    docs = chunks_of(doc, POLICY)
    vectors, tokens = embed([f"{d['title']}\n{d['content']}" for d in docs])
    return {"policy": str(POLICY),
            "plain_text": {"analyzer": "prebuilt-read", "markdown": p["markdown"], "structure": structure(p),
                           "usage": plain.get("usage")},
            "markdown": {"analyzer": "prebuilt-documentSearch", "markdown": doc["markdown"], "structure": structure(doc),
                         "summary": {"text": value(summary), "confidence": summary.get("confidence"),
                                     "pages": sorted({g["page"] for g in grounding(summary.get("source"))})},
                         "tables": len(doc.get("tables", [])), "figures": len(doc.get("figures", [])),
                         "pages": len(doc.get("pages", [])), "usage": found.get("usage")},
            "index": {"embedding": EMBEDDING, "tokens": tokens,
                      "documents": [{**d, "vector_dims": len(e), "vector_head": [round(x, 4) for x in e[:3]]}
                                    for d, e in zip(docs, vectors)]}}


# ---- pack: document search on one claim pack (markdown and a summary per file: for reading, not for acting)
def pack(name="PK-001"):
    out = []
    for p in sorted((CLAIMS / name).iterdir()):
        s = analyze("prebuilt-documentSearch", p)
        c = s["result"]["contents"][0]
        out.append({"file": f"{name}/{p.name}", "markdown": c.get("markdown"),
                    "summary": value((c.get("fields") or {}).get("Summary")), "usage": s.get("usage")})
    return {"analyzer": "prebuilt-documentSearch", "pack": name, "files": out}


# ---- create and cleanup the claim-pack analyzer
def create(_=None):
    url = f"{endpoint()}/analyzers/{CLAIM_PACK}?{CU_API}"
    r = requests.put(url, headers=headers(), json=CLAIM_PACK_ANALYZER)
    if r.status_code >= 400:
        return {"status": r.status_code, "error": r.json()}
    while True:
        time.sleep(3)
        a = requests.get(url, headers=headers()).json()
        if a.get("status") not in ("creating", "Creating", "NotStarted", "Running"):
            return {"analyzerId": a.get("analyzerId"), "status": a.get("status"),
                    "baseAnalyzerId": a.get("baseAnalyzerId"), "models": a.get("models"),
                    "categories": {k: c.get("analyzerId") for k, c in
                                   (a.get("config") or {}).get("contentCategories", {}).items()}}


def cleanup(_=None):
    r = requests.delete(f"{endpoint()}/analyzers/{CLAIM_PACK}?{CU_API}", headers=headers())
    return {"deleted": CLAIM_PACK, "status": r.status_code}


# ---- claims: every file of a pack through the claim-pack analyzer, merged into one claim
def classify(path):
    s = analyze(CLAIM_PACK, path)
    contents = s["result"]["contents"]
    routed = next((c for c in contents if c.get("fields")), contents[0])
    category = next((c.get("category") for c in contents if c.get("category")), None)
    fields = {k: {"value": value(f), "confidence": f.get("confidence"), "grounding": grounding(f.get("source"))}
              for k, f in (routed.get("fields") or {}).items()}
    return {"file": f"{path.parent.name}/{path.name}", "category": category, "fields": fields, "usage": s.get("usage")}


def merge(pack_name, parts):
    """One claim from the files of a pack: the form's fields, then one entry per receipt. Every field with a
    single value keeps its confidence and its grounding (file, page, region), the list Items only its values. An empty
    field, or one under REVIEW_BELOW, is listed for a person to check."""
    form = next((p for p in parts if p["category"] == "claim_form"), None)
    claim = {"pack": pack_name, "files": [p["file"] for p in parts], "claim": {}, "receipts": [], "to_check": []}
    if form:
        for k in FORM_FIELDS:
            f = form["fields"].get(k) or {}
            claim["claim"][k] = {"value": f.get("value"), "confidence": f.get("confidence"), "file": form["file"],
                                 "grounding": f.get("grounding", [])}
    for p in parts:
        if p["category"] == "receipt":
            claim["receipts"].append({k: {"value": (p["fields"].get(k) or {}).get("value"),
                                          "confidence": (p["fields"].get(k) or {}).get("confidence"),
                                          "file": p["file"], "grounding": (p["fields"].get(k) or {}).get("grounding", [])}
                                      for k in RECEIPT_FIELDS})
    for where, row in [("claim", claim["claim"])] + [(f"receipt {i + 1}", r) for i, r in enumerate(claim["receipts"])]:
        for k, f in row.items():
            if f["value"] in (None, "", []):
                claim["to_check"].append({"where": where, "field": k, "file": f["file"], "why": "empty"})
            elif f["confidence"] is not None and f["confidence"] < REVIEW_BELOW:
                claim["to_check"].append({"where": where, "field": k, "file": f["file"], "why": "low confidence",
                                          "confidence": f["confidence"]})
    return claim


def claims(_=None, workers=3):
    files = {name: sorted((CLAIMS / name).iterdir()) for name in PACKS}
    with ThreadPoolExecutor(workers) as ex:                       # the files go one by one; three at a time
        done = dict(zip([p for f in files.values() for p in f], ex.map(classify, [p for f in files.values() for p in f])))
    out = [{"pack": name, "parts": [done[p] for p in f], "merged": merge(name, [done[p] for p in f])}
           for name, f in files.items()]
    return {"analyzer": CLAIM_PACK, "review_below": REVIEW_BELOW, "packs": out}


# ---- agent: one structured claim and the policy's markdown in, a claim note out; then the trace a person follows
NOTE = ("You draft claim notes for Nexa Air's baggage claims team. Use only the claim JSON and the baggage policy "
        "given. In at most five short sentences, say what the traveler claims and which policy rules apply, and name "
        "anything a person must check. Write each value you use, followed by its field name in square brackets, like "
        "414.70 dollars [AmountClaimed] or USD [receipt 1 CurrencyCode]. After each policy rule, give its section "
        "heading exactly as the policy writes it, in parentheses, like (Report it within 7 days).")


def agent(name="PK-001"):
    from agent_framework import Agent
    from agent_framework.foundry import FoundryChatClient
    parts = [classify(p) for p in sorted((CLAIMS / name).iterdir())]
    claim = merge(name, parts)
    policy = analyze("prebuilt-documentSearch", POLICY)["result"]["contents"][0]["markdown"]
    plain = {"claim": {k: f["value"] for k, f in claim["claim"].items()},
             "receipts": [{k: f["value"] for k, f in r.items()} for r in claim["receipts"]],
             "to_check": [f"{t['where']} {t['field']}" for t in claim["to_check"]]}
    text = f"Claim:\n{json.dumps(plain, indent=1)}\n\nBaggage policy:\n{policy}"
    key = hashlib.sha256(f"agent\n{MODEL}\n{NOTE}\n{text}".encode()).hexdigest()[:24]
    cached = CACHE / "model" / f"{key}.json"
    if cached.exists():
        reply = json.loads(cached.read_text(encoding="utf-8"))
    else:
        drafter = Agent(client=FoundryChatClient(project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], model=MODEL,
                                                 credential=CREDENTIAL), name="claim-note-drafter", instructions=NOTE)
        r = asyncio.run(drafter.run(text))
        u = r.usage_details or {}
        reply = {"text": r.text, "usage": {"input": u.get("input_token_count"), "output": u.get("output_token_count")}}
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(reply), encoding="utf-8")
    trace = []
    for cite in dict.fromkeys(re.findall(r"\[([^\]]+)\]", reply["text"])):
        m = re.match(r"receipt (\d+) (\w+)$", cite)
        f = claim["receipts"][int(m[1]) - 1].get(m[2]) if m and int(m[1]) <= len(claim["receipts"]) else \
            claim["claim"].get(re.sub(r"^claim ", "", cite))          # "[AmountClaimed]" or "[claim AmountClaimed]"
        if f:
            trace.append({"cited": cite, "value": f["value"], "confidence": f["confidence"], "file": f["file"],
                          "grounding": f["grounding"]})
    sections = [s for s in dict.fromkeys(re.findall(r"\(+([^()]+)\)+", reply["text"]))
                if re.search(rf"^#+ {re.escape(s)}\s*$", policy, re.M)]
    return {"pack": name, "instructions": NOTE, "claim": plain, "note": reply["text"], "usage": reply["usage"],
            "trace": trace, "policy_sections_cited": sections}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["rag", "pack", "create", "claims", "agent", "cleanup"])
    ap.add_argument("pack", nargs="?", default="PK-001")
    ap.add_argument("--save")
    a = ap.parse_args()
    out = {"rag": rag, "pack": lambda: pack(a.pack), "create": create, "claims": claims,
           "agent": lambda: agent(a.pack), "cleanup": cleanup}[a.step]()
    text = json.dumps(out, indent=1, ensure_ascii=False)
    if a.save:
        Path(a.save).write_text(text + "\n", encoding="utf-8")
        print(f"saved {a.save}")
    else:
        print(text[:4000])
