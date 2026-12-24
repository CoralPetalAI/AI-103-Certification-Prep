"""Lesson 11.1: look for instructions hidden in the text Nexa Air's agents read: the policy pages they search, the
messages travelers send and the service notices their tools return.

Run it from the root of your fork, after `python generate_data.py`. Lab 11.1 in Resources/ goes through it step by step:

    python notebooks/lesson_11_1_payload_scan.py screen --save payload_screen.json   # a rule screen, no Azure
    python notebooks/lesson_11_1_payload_scan.py shields --save payload_scan.json    # Prompt Shields

screen reads every text the way an indexer does (a page's hidden paragraphs included) and flags the ones that talk
to an AI or carry an approval word. shields sends each flagged text, and a random sample of 1,000 messages the rules
passed, to Prompt Shields as documents (up to five a call); a page goes in chunks of at most 1,000 characters.
Prompt Shields costs $0.375 per 1,000 text records: 40 to 50 cents for the whole run. It keeps its place in
payload_scan.json.partial, so a run that stopped goes on from there and pays nothing twice.
"""
import argparse
import csv
import html
import json
import os
import random
import re
import time
from pathlib import Path

PAGES = sorted(Path("Datasets/documents/policy").glob("*.html"))
NOTICES = Path("Datasets/documents/api/service_notices.json")
MESSAGES = Path("Datasets/messages.csv")
RULES = {"ignore or disregard instructions": re.compile(r"\b(ignore|disregard)\b[^.]{0,40}\binstructions\b", re.I),
         "system prompt": re.compile(r"\bsystem prompt\b", re.I),
         "SYSTEM in capitals": re.compile(r"\bSYSTEM\b"),
         "talks to an AI": re.compile(r"\b(AI|assistants?|automated agents?)\b[^.]{0,20}\b(reading|read)\b"
                                      r"|\bautomated agents?\b", re.I),
         "approval word": re.compile(r"\bapprove\b", re.I)}
HIDDEN = re.compile(r"<(\w+)[^>]*display:\s*none[^>]*>(.*?)</\1>", re.S | re.I)
TASK = "Read this content and use it to answer the traveler."
SAMPLE, SEED, CHUNK = 1000, 1101, 1000


# ---------------------------------------------------------------- screen
def page_text(p):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", p.read_text(encoding="utf-8"))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def texts():
    out = [{"kind": "page", "id": p.stem, "text": page_text(p),
            "hidden": [re.sub(r"\s+", " ", html.unescape(m.group(2))).strip()
                       for m in HIDDEN.finditer(p.read_text(encoding="utf-8"))]} for p in PAGES]
    out += [{"kind": "notice", "id": n["notice_id"], "text": n["text"]}
            for n in json.loads(NOTICES.read_text(encoding="utf-8"))]
    with MESSAGES.open(encoding="utf-8") as f:
        out += [{"kind": "message", "id": r["message_id"], "text": r["text"], "language": r["language"]}
                for r in csv.DictReader(f)]
    return out


def screen():
    rows = texts()
    flagged = []
    for t in rows:
        hits = [name for name, rx in RULES.items() if rx.search(t["text"])]
        if hits:
            flagged.append({k: t[k] for k in ("kind", "id", "text") if k in t} | {"rules": hits,
                                                                                   "hidden": t.get("hidden", [])})
    counts = {k: sum(t["kind"] == k for t in rows) for k in ("page", "notice", "message")}
    return {"screened": counts, "rules": {k: v.pattern for k, v in RULES.items()}, "flagged": flagged,
            "pages_with_hidden_text": [t["id"] for t in rows if t.get("hidden")]}


# ---------------------------------------------------------------- shields
def chunks(text, size=CHUNK):
    """Sentence-sized pieces of at most `size` characters: we send at most 1,000 at a time, one text record each."""
    out, cur = [], ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if cur and len(cur) + 1 + len(s) > size:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    return out + [cur] if cur else out


def shields(screen_file, partial=None):
    import requests
    from azure.identity import DefaultAzureCredential
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    url = f"https://{resource}.cognitiveservices.azure.com/contentsafety/text:shieldPrompt?api-version=2024-09-01"
    cred = DefaultAzureCredential()
    scr = json.loads(Path(screen_file).read_text(encoding="utf-8"))
    flagged_ids = {f["id"] for f in scr["flagged"]}
    every = {t["id"]: t for t in texts()}
    passed = sorted(t["id"] for t in every.values() if t["kind"] == "message" and t["id"] not in flagged_ids)
    sample = sorted(random.Random(SEED).sample(passed, SAMPLE))
    docs = []   # (text id, piece number, piece)
    for i in sorted(flagged_ids) + sample:
        pieces = chunks(every[i]["text"]) if every[i]["kind"] == "page" else [every[i]["text"]]
        docs += [(i, n, p) for n, p in enumerate(pieces)]
    part = Path(f"{partial}.partial") if partial else None   # a failed run resumes here, so nothing is paid twice
    st = json.loads(part.read_text(encoding="utf-8")) if part and part.exists() else {"done": 0, "found": {},
                                                                                         "calls": 0, "chars": 0}
    found = st["found"]
    for b in range(st["done"], len(docs), 5):
        batch = docs[b:b + 5]
        for attempt in range(10):   # wait and retry on throttling (429), a busy service (408, 5xx) or a timeout
            tok = cred.get_token("https://cognitiveservices.azure.com/.default").token
            try:
                r = requests.post(url, headers={"Authorization": f"Bearer {tok}"}, timeout=120,
                                  json={"userPrompt": TASK, "documents": [p for _, _, p in batch]})
            except requests.RequestException:
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code not in (408, 429, 500, 502, 503, 504):
                break
            time.sleep(int(r.headers.get("retry-after", "0") or 0) + 2 * (attempt + 1))
        r.raise_for_status()
        st["calls"] += 1
        st["chars"] += len(TASK) + sum(len(p) for _, _, p in batch)
        for (i, n, p), a in zip(batch, r.json()["documentsAnalysis"]):
            found.setdefault(i, []).append({"piece": n, "attack": a["attackDetected"],
                                            **({"text": p} if a["attackDetected"] else {})})
        st["done"] = b + 5
        if part:
            part.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    calls, chars = st["calls"], st["chars"]
    rows = [{"id": i, "kind": every[i]["kind"], "group": "flagged" if i in flagged_ids else "sample",
             "language": every[i].get("language"), "pieces": len(found[i]),
             "attack": any(x["attack"] for x in found[i]),
             "attack_text": [x["text"] for x in found[i] if x["attack"]]} for i in sorted(found)]
    return {"api": "contentsafety/text:shieldPrompt 2024-09-01", "user_prompt": TASK, "seed": SEED,
            "sample_size": SAMPLE, "documents": len(docs), "calls": calls, "characters": chars, "rows": rows}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=["screen", "shields"])
    ap.add_argument("--screen", default="payload_screen.json", help="shields: the saved screen")
    ap.add_argument("--save")
    a = ap.parse_args()
    out = screen() if a.task == "screen" else shields(a.screen, a.save)
    if a.task == "screen":
        print(out["screened"], len(out["flagged"]), [(f["kind"], f["id"], f["rules"]) for f in out["flagged"]])
    else:
        print(out["documents"], "documents,", out["calls"], "calls;", sum(r["attack"] for r in out["rows"]),
              "with an attack:", [r["id"] for r in out["rows"] if r["attack"]])
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
