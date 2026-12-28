"""Lesson 9.1: turn Nexa Air's photos, calls and clips into text with Content Understanding's search analyzers, then
push that text into the index that the indexer fills (lesson_9_1_ingest.py).

Run it from the root of your fork, after `lesson_9_1_ingest.py create`, because the index must exist, and after
`lesson_7_5_cu_analyze.py defaults`, which maps the analyzers' model name to your gpt-5.4-mini deployment, once per
resource. Lab 9.1 in Resources/ goes through it step by step:

    python notebooks/lesson_9_1_media_to_text.py analyze --save media_run.json   # 40 photos, 10 calls, 2 clips
    python notebooks/lesson_9_1_media_to_text.py push media_run.json --save push_run.json

analyze: prebuilt-imageSearch describes each photo in one paragraph; prebuilt-audioSearch transcribes each call with
its speakers and writes a summary; prebuilt-videoSearch splits each clip into segments, each with a start time, a
description and the transcript. Every run of analyze is paid again: ours cost about $0.20.

push: one search document per photo, per call and per clip segment, with its source_type, source_path and start time,
uploaded in batches with mergeOrUpload. It reads the saved file, so it costs nothing.

It reads FOUNDRY_PROJECT_ENDPOINT, SEARCH_ENDPOINT and SEARCH_ADMIN_KEY. For Content Understanding you sign in with
`az login`, no key in the code: the Foundry User role from your lab's setup covers it. The index takes the admin key.
"""
import argparse
import base64
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from azure.identity import DefaultAzureCredential

CU_API = "api-version=2025-11-01"
SEARCH_API = "api-version=2026-10-01"
INDEX = "nexa-ops"
MEDIA = Path("Datasets/media")
MODEL_KEY = "prebuilt-analyzer-completion-mini"         # the name the prebuilt analyzers use for their model
BATCH = 25

# ---- what goes in: the 40 airport and aircraft scenes, Lesson 8.5's ten English storm-week calls, two clips
ANALYZERS = {"photo": ("prebuilt-imageSearch", "image/jpeg"),
             "call": ("prebuilt-audioSearch", "audio/mpeg"),
             "clip": ("prebuilt-videoSearch", "video/mp4")}


def manifest():
    p = Path("Nexa-Air-Data-Scripts/media/media_public_manifest.json")
    return json.loads(p.read_text(encoding="utf-8"))


def items():
    m = manifest()
    photos = [f["file"] for f in m["files"] if f["file"].startswith("images/scenes/")]
    calls = [c["file"] for c in m["calls"] if c["language"] == "en"
             and "2026-12-21" <= c["flight_date"] <= "2026-12-27"]
    clips = [f"clips/{c}.mp4" for c in ("CLIP-1", "CLIP-2")]
    return [(kind, Path(f).stem, f) for kind, files in (("photo", photos), ("call", calls), ("clip", clips))
            for f in files]


CREDENTIAL = DefaultAzureCredential()


def cu_headers():
    tok = CREDENTIAL.get_token("https://cognitiveservices.azure.com/.default").token
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def cu_endpoint():
    return os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/api/projects/")[0] + "/contentunderstanding"


def analyze_one(analyzer, path, mime, tries=6):
    """One file, inline, through one analyzer; waits for the result. Retries when the model is throttled."""
    body = {"inputs": [{"data": base64.b64encode(Path(path).read_bytes()).decode(), "mimeType": mime}]}
    s = {"status": "Failed", "error": "throttled on every try (HTTP 429)"}
    for attempt in range(tries):
        r = requests.post(f"{cu_endpoint()}/analyzers/{analyzer}:analyze?{CU_API}", headers=cu_headers(), json=body)
        if r.status_code == 429:
            time.sleep(int(r.headers.get("retry-after", "20") or 20) + 5)
            continue
        r.raise_for_status()
        op = r.headers["Operation-Location"]
        while True:
            time.sleep(3)
            s = requests.get(op, headers=cu_headers()).json()
            if s.get("status") not in ("Running", "NotStarted"):
                break
        if s["status"] == "Succeeded":
            return s
        time.sleep(20 * (attempt + 1))
    return s


def text_of(c):
    """The parts of one content item an index needs: its summary, its markdown, its time span and speakers."""
    f = (c.get("fields") or {}).get("Summary") or {}
    return {"kind": c.get("kind"), "startTimeMs": c.get("startTimeMs"), "endTimeMs": c.get("endTimeMs"),
            "summary": f.get("valueString"), "markdown": c.get("markdown"),
            "phrases": [{"speaker": p.get("speaker"), "startTimeMs": p.get("startTimeMs"), "text": p.get("text")}
                        for p in c.get("transcriptPhrases", [])]}


def analyze(_=None):
    def run(item):
        kind, iid, file = item
        analyzer, mime = ANALYZERS[kind]
        path = MEDIA / file
        t0 = time.time()
        s = analyze_one(analyzer, path, mime)
        row = {"kind": kind, "id": iid, "file": file, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
               "analyzer": analyzer, "status": s.get("status"), "seconds": round(time.time() - t0, 1)}
        if s.get("status") == "Succeeded":
            row["contents"] = [text_of(c) for c in s["result"]["contents"]]
            row["usage"] = s.get("usage")
        else:
            row["error"] = s.get("error")
        print(kind, iid, row["status"], row["seconds"])
        return row
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(run, items()))
    return {"api_version": CU_API.split("=")[1], "model": MODEL_KEY, "items": rows}


def documents(run):
    """One search document per photo, per call and per clip segment. A file whose analysis failed is named and left out."""
    built = manifest()["built"] + "T00:00:00Z"
    docs = []
    for it in run["items"]:
        if not it.get("contents"):
            e = it.get("error")
            print("not pushed:", it["file"], "|", (e.get("message") if isinstance(e, dict) else e) or it["status"])
            continue
        c0 = it["contents"]
        base = {"source_type": it["kind"], "source_path": f"Datasets/media/{it['file']}", "last_modified": built}
        if it["kind"] == "photo":
            docs.append({**base, "id": f"photo-{it['id']}", "title": Path(it["file"]).name,
                         "content": c0[0]["summary"]})
        elif it["kind"] == "call":
            lines = [f"{p['speaker']}: {p['text']}" for p in c0[0]["phrases"]]
            docs.append({**base, "id": f"call-{it['id']}", "title": Path(it["file"]).name,
                         "content": c0[0]["summary"] + "\n" + "\n".join(lines)})
        else:                                             # a clip: one document per segment
            for n, seg in enumerate(c for c in c0 if c.get("startTimeMs") is not None and c.get("summary")):
                docs.append({**base, "id": f"clip-{it['id']}-{n}", "title": f"{Path(it['file']).name} segment {n + 1}",
                             "content": "\n".join([seg["summary"]] + [f"{p['speaker']}: {p['text']}" for p in seg["phrases"]]),
                             "start_seconds": seg["startTimeMs"] / 1000})
    return docs


def push(run_file):
    run = json.loads(Path(run_file).read_text(encoding="utf-8"))
    docs = documents(run)
    url = f"{os.environ['SEARCH_ENDPOINT'].rstrip('/')}/indexes/{INDEX}/docs/index?{SEARCH_API}"
    hdr = {"api-key": os.environ["SEARCH_ADMIN_KEY"], "Content-Type": "application/json"}
    batches = []
    for i in range(0, len(docs), BATCH):
        body = {"value": [{"@search.action": "mergeOrUpload", **d} for d in docs[i:i + BATCH]]}
        r = requests.post(url, headers=hdr, json=body)
        res = r.json().get("value", [])
        batches.append({"http": r.status_code, "sent": len(body["value"]), "ok": sum(x["status"] for x in res)})
        print("batch", len(batches), batches[-1])
    return {"index": INDEX, "action": "mergeOrUpload", "batch_size": BATCH, "batches": batches,
            "by_type": {k: sum(d["source_type"] == k for d in docs) for k in ANALYZERS},
            "documents": [{k: d.get(k) for k in ("id", "title", "source_type", "start_seconds")} for d in docs]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["analyze", "push"])
    ap.add_argument("run_file", nargs="?")
    ap.add_argument("--save")
    a = ap.parse_args()
    out = analyze() if a.step == "analyze" else push(a.run_file)
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print("saved", a.save)
