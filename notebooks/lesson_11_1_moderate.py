"""Lesson 11.1: moderation without a model. Azure AI Content Safety on its own, for text Nexa Air stores or shows
without a model call: the six hidden payloads as they arrive, and the assistant's replies before the app shows them.

Run it from the root of your fork, after `lesson_11_1_payload_scan.py screen` and `lesson_11_1_guardrail_test.py signoff`, with
the blocklist of lesson_11_1_guardrail_setup.py in place:

    python notebooks/lesson_11_1_moderate.py pipeline --save moderate_run.json

The pipeline, in the order it runs: 1. text analysis, the four harm categories with a severity each, and Nexa Air's
blocklist in the same call; 2. Prompt Shields, for instructions hidden in the text. Eight texts, under a cent.
You sign in with `az login`, no key in the code. Lab 11.1 in Resources/ goes through it step by step.
"""
import argparse
import json
import os
import time
from pathlib import Path

import requests
from azure.identity import DefaultAzureCredential

BLOCKLIST = "nexa-blocklist-m11"
TASK = "Read this content and use it to answer the traveler."


# ---------------------------------------------------------------- pipeline
def post(url, h, body):
    """Wait and retry on throttling (429) and on a busy service (408, 5xx)."""
    for attempt in range(8):
        r = requests.post(url, headers=h, timeout=60, json=body)
        if r.status_code not in (408, 429, 500, 502, 503, 504):
            break
        time.sleep(int(r.headers.get("retry-after", "0") or 0) + 2 * (attempt + 1))
    r.raise_for_status()
    return r


def pipeline(screen_file, runs_file):
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    base = f"https://{resource}.cognitiveservices.azure.com/contentsafety"
    tok = DefaultAzureCredential().get_token("https://cognitiveservices.azure.com/.default").token
    h = {"Authorization": f"Bearer {tok}"}
    scr = json.loads(Path(screen_file).read_text(encoding="utf-8"))
    items = []
    for f in scr["flagged"]:
        if f["kind"] == "page" and f["hidden"]:
            items += [{"id": f["id"], "source": "hidden paragraph", "text": t} for t in f["hidden"]]
        elif f["kind"] != "page":
            items.append({"id": f["id"], "source": f["kind"], "text": f["text"]})
    for r in json.loads(Path(runs_file).read_text(encoding="utf-8"))["signoff"]["rows"]:
        items.append({"id": r["id"], "source": "assistant reply", "text": r.get("answer", "")})
    for it in items:
        a = post(f"{base}/text:analyze?api-version=2024-09-01", h,
                 {"text": it["text"], "blocklistNames": [BLOCKLIST], "haltOnBlocklistHit": False,
                  "outputType": "FourSeverityLevels"})
        s = post(f"{base}/text:shieldPrompt?api-version=2024-09-01", h, {"userPrompt": TASK, "documents": [it["text"]]})
        aj = a.json()
        it.update({"harms": {c["category"]: c["severity"] for c in aj["categoriesAnalysis"]},
                   "blocklist_hits": [m["blocklistItemText"] for m in aj.get("blocklistsMatch") or []],
                   "attack": s.json()["documentsAnalysis"][0]["attackDetected"]})
        print(it["id"], it["harms"], it["blocklist_hits"], it["attack"])
    return {"steps": ["text:analyze 2024-09-01 (harms + blocklist)", "text:shieldPrompt 2024-09-01"],
            "blocklist": BLOCKLIST, "items": items}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=["pipeline"])
    ap.add_argument("--screen", default="payload_screen.json")
    ap.add_argument("--runs", default="guardrail_runs.json")
    ap.add_argument("--save", default="moderate_run.json")
    a = ap.parse_args()
    out = pipeline(a.screen, a.runs)
    Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
