"""Lesson 7.5: Azure Content Understanding in Foundry Tools on Nexa Air's bag photos and clips.

A prebuilt analyzer; an analyzer of our own that finds damage, the damaged part and where it is; and a pair of video
analyzers that split a clip into shots and say in which one a bag falls.

Run it from the root of your fork, after `python generate_data.py` (its last step downloads the photos and clips), with
your lab set up as in Lab 4.1. Lab 7.5 in Resources/ goes through it step by step:

    python notebooks/lesson_7_5_cu_analyze.py defaults                        # once per resource
    python notebooks/lesson_7_5_cu_analyze.py create                          # our analyzers, again after every change
    python notebooks/lesson_7_5_cu_analyze.py prebuilt --save prebuilt.json   # prebuilt-imageSearch, 10 photos
    python notebooks/lesson_7_5_cu_analyze.py photos --save photos.json       # the damage analyzer, 120 photos
    python notebooks/lesson_7_5_cu_analyze.py clips --save clips.json         # the video analyzer, 6 clips
    python notebooks/lesson_7_5_cu_analyze.py crop --box W:H:X:Y              # a box out of CLIP-3: my_crop.mp4
    python notebooks/lesson_7_5_cu_analyze.py clips --clip my_crop.mp4        # the video analyzer on a file of yours
    python notebooks/lesson_7_5_cu_analyze.py delete                          # our analyzers are gone

Content Understanding runs your analyzers with a model you deployed, here gpt-5.4-mini. `defaults` maps the names the
analyzers ask for to your deployment, and creates nothing. Each analyze request names the deployment, too. Analyzers
like these take one file per request. They stay in your resource until you delete them, at no cost.

On our runs (20 Dec 2026), a photo cost about a sixth of a cent, and a clip of 30 to 60 seconds two to five cents.
Project 3 reads photos.json, with all 120 photos.

`crop` calls ffmpeg on your computer, without Azure: it cuts the box you choose, in pixels, out of every frame of a clip.

You sign in with `az login`, no key in the code. The Foundry User role from your lab's setup covers Content
Understanding.
"""
import argparse
import base64
import json
import os
import subprocess
import time
from pathlib import Path

import requests
from azure.identity import DefaultAzureCredential, get_bearer_token_provider

API = "api-version=2025-11-01"
DEPLOYMENT = "gpt-5.4-mini"
MEDIA = Path("Datasets/media")
PHOTO_ANALYZER = "nexaBagDamage"
VIDEO_ANALYZER = "nexaBagHandling"

PHOTO = {
    "description": "Nexa Air bag photos: is the bag damaged, how, which component, and where",
    "baseAnalyzerId": "prebuilt-image",
    "models": {"completion": DEPLOYMENT},
    "config": {"returnDetails": True},
    "fieldSchema": {"name": "BagDamage", "fields": {
        "BagType": {"type": "string", "method": "classify",
                    "enum": ["hard-shell suitcase", "soft suitcase", "duffel bag", "backpack", "garment bag", "other"],
                    "description": "The kind of bag in the photo."},
        "Damaged": {"type": "boolean", "method": "generate",
                    "description": "True only if the photo shows visible damage to the bag: a tear, a broken or "
                                   "missing wheel or handle, or a crushed or dented shell. Dirt or wear is not damage."},
        "DamageType": {"type": "string", "method": "classify",
                       "enum": ["none", "torn", "broken wheel or handle", "crushed"],
                       "description": "The main damage visible, or none."},
        "DamagedComponent": {"type": "string", "method": "generate",
                             "description": "The part of the bag that is damaged (for example fabric, zipper, "
                                            "wheel, handle, shell, corner), or none."},
        "DamageRegion": {"type": "string", "method": "generate",
                         "description": "Where the damage is, on the bag and in the photo (for example 'lower left "
                                        "corner of the bag, bottom left of the photo'), or none."},
    }},
}
SHOT_ANALYZER = "nexaBagHandlingShot"
SHOT = {           # runs on each segment the parent finds
    "description": "One shot of a Nexa Air baggage-hall, ramp or gate clip: where it is, and does a bag fall",
    "baseAnalyzerId": "prebuilt-video",
    "models": {"completion": DEPLOYMENT},
    "config": {"returnDetails": True},
    "fieldSchema": {"name": "BagHandling", "fields": {
        "Setting": {"type": "string", "method": "generate",
                    "description": "Where the shot is: baggage hall, ramp, gate or other, in a few words."},
        "BagFalls": {"type": "boolean", "method": "generate",
                     "description": "True only if a bag visibly drops or falls during this segment."},
        "FallDescription": {"type": "string", "method": "generate",
                            "description": "If a bag falls: what falls, from where, and where it lands; else none."},
    }},
}
VIDEO = {          # splits a clip into shots and routes each shot to SHOT_ANALYZER
    "description": "Nexa Air baggage-hall, ramp and gate clips: one segment per shot",
    "baseAnalyzerId": "prebuilt-video",
    "models": {"completion": DEPLOYMENT},
    "config": {"returnDetails": True, "enableSegment": True,
               "contentCategories": {"shot": {"description": "Split the clip at every camera cut, so each segment is "
                                                             "one continuous shot. Segments don't overlap.",
                                              "analyzerId": SHOT_ANALYZER}}},
}


def endpoint():
    return os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/api/projects/")[0] + "/contentunderstanding"


CREDENTIAL = DefaultAzureCredential(process_timeout=60)     # give a slow `az` a minute, not ten seconds
TOKEN = get_bearer_token_provider(CREDENTIAL, "https://cognitiveservices.azure.com/.default")   # keeps the token until it's close to expiring


def headers():
    return {"Authorization": f"Bearer {TOKEN()}", "Content-Type": "application/json"}


def defaults(_=None):
    """Map the model names our analyzers use to your deployment (one-time setup per Foundry resource)."""
    body = {"modelDeployments": {DEPLOYMENT: DEPLOYMENT, "prebuilt-analyzer-completion-mini": DEPLOYMENT}}
    r = requests.patch(f"{endpoint()}/defaults?{API}", headers={**headers(), "Content-Type": "application/merge-patch+json"},
                       json=body)
    r.raise_for_status()
    print(r.json())


def create(_=None):
    for name, body in ((PHOTO_ANALYZER, PHOTO), (SHOT_ANALYZER, SHOT), (VIDEO_ANALYZER, VIDEO)):
        r = requests.put(f"{endpoint()}/analyzers/{name}?{API}&allowReplace=true", headers=headers(), json=body)
        r.raise_for_status()
        op = r.headers.get("Operation-Location")
        while op:
            s = requests.get(op, headers=headers()).json()
            if s.get("status") not in ("Running", "NotStarted"):
                break
            time.sleep(2)
        print(name, requests.get(f"{endpoint()}/analyzers/{name}?{API}", headers=headers()).json().get("status"))


def analyze(analyzer, path, mime, model_key, tries=8):
    """One file, inline, with our model deployment named in the request. Retries when the model is throttled."""
    body = {"inputs": [{"data": base64.b64encode(Path(path).read_bytes()).decode(), "mimeType": mime}],
            "modelDeployments": {model_key: DEPLOYMENT}}
    s = {"status": "Failed", "error": "throttled on every try (HTTP 429)"}
    for attempt in range(tries):
        t0 = time.time()
        r = requests.post(f"{endpoint()}/analyzers/{analyzer}:analyze?{API}", headers=headers(), json=body)
        if r.status_code == 429:
            time.sleep(int(r.headers.get("retry-after", "20") or 20) + 5)
            continue
        r.raise_for_status()
        op = r.headers["Operation-Location"]
        while True:
            time.sleep(3)
            s = requests.get(op, headers=headers()).json()
            if s.get("status") not in ("Running", "NotStarted"):
                break
        if s["status"] == "Succeeded":
            return {**s, "attempts": attempt + 1, "seconds": round(time.time() - t0, 1)}
        time.sleep(20 * (attempt + 1))      # a failed job (often a throttled model): wait, then once more
    return {**s, "attempts": tries}


def value(f):
    if f is None:
        return None
    return f.get("valueString", f.get("valueBoolean", f.get("valueNumber", f.get("valueInteger"))))


def prebuilt(_=None):
    rows = []
    for i in range(1, 11):
        bid = f"BAG-{i:03d}"
        s = analyze("prebuilt-imageSearch", MEDIA / "images/bags" / f"{bid}.jpg", "image/jpeg",
                    "prebuilt-analyzer-completion-mini")
        if s.get("status") != "Succeeded":
            print(bid, "FAILED", s.get("error"))
            continue
        c = s["result"]["contents"][0]
        rows.append({"image": bid, "summary": value(c["fields"].get("Summary")), "usage": s.get("usage")})
        print(bid, rows[-1]["summary"][:90])
    return {"analyzer": "prebuilt-imageSearch", "deployment": DEPLOYMENT, "photos": rows}


def photos(_=None):
    rows = []
    for i in range(1, 121):
        bid = f"BAG-{i:03d}"
        s = analyze(PHOTO_ANALYZER, MEDIA / "images/bags" / f"{bid}.jpg", "image/jpeg", DEPLOYMENT)
        if s.get("status") != "Succeeded":
            rows.append({"image": bid, "status": s.get("status"), "error": s.get("error")})
            print(bid, "FAILED", s.get("error"))
            continue
        f = s["result"]["contents"][0]["fields"]
        rows.append({"image": bid, "status": "Succeeded", **{k: value(f.get(k)) for k in PHOTO["fieldSchema"]["fields"]},
                     "usage": s.get("usage"), "attempts": s["attempts"]})
        print(bid, rows[-1]["Damaged"], rows[-1]["DamageType"], "|", rows[-1]["DamagedComponent"], "|",
              rows[-1]["DamageRegion"])
    return {"analyzer": PHOTO_ANALYZER, "definition": PHOTO, "deployment": DEPLOYMENT, "photos": rows}


def clips(a=None):
    rows = []
    files = [Path(a.clip)] if a is not None and a.clip else [MEDIA / "clips" / f"CLIP-{i}.mp4" for i in range(1, 7)]
    for path in files:
        cid = path.stem
        s = analyze(VIDEO_ANALYZER, path, "video/mp4", DEPLOYMENT)
        if s.get("status") != "Succeeded":
            rows.append({"clip": cid, "status": s.get("status"), "error": s.get("error")})
            print(cid, "FAILED", s.get("error"))
            continue
        segments = []
        for c in s["result"]["contents"]:
            if c.get("kind") != "audioVisual":
                continue
            segments.append({"start_ms": c.get("startTimeMs"), "end_ms": c.get("endTimeMs"),
                             "category": c.get("category"),
                             "analyzer": c.get("analyzerId"),
                             **{k: value((c.get("fields") or {}).get(k)) for k in SHOT["fieldSchema"]["fields"]}})
        rows.append({"clip": cid, "status": "Succeeded", "segments": segments, "usage": s.get("usage"),
                     "attempts": s["attempts"], "raw_contents": len(s["result"]["contents"])})
        print(cid, [(g["start_ms"], g["end_ms"], g["BagFalls"]) for g in segments])
    return {"analyzer": VIDEO_ANALYZER, "definition": VIDEO, "shot_definition": SHOT, "deployment": DEPLOYMENT,
            "clips": rows}


def crop(a):
    if not a.box:
        raise SystemExit("crop needs --box W:H:X:Y, the box to keep in pixels (width, height, left, top)")
    src, out = Path(a.clip) if a.clip else MEDIA / "clips" / "CLIP-3.mp4", Path(a.out)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", f"crop={a.box}", "-c:a", "copy",
                    str(out)], check=True)
    print(out, "<-", src, "crop", a.box)


def delete(_=None):
    for name in (VIDEO_ANALYZER, SHOT_ANALYZER, PHOTO_ANALYZER):
        print(name, requests.delete(f"{endpoint()}/analyzers/{name}?{API}", headers=headers()).status_code)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["defaults", "create", "prebuilt", "photos", "clips", "crop", "delete"])
    ap.add_argument("--save")
    ap.add_argument("--clip", help="clips: analyze this one video file instead of the six (for example a cropped clip); "
                                "crop: the clip to cut (default CLIP-3)")
    ap.add_argument("--box", help="crop: W:H:X:Y in pixels, the box to keep")
    ap.add_argument("--out", default="my_crop.mp4", help="crop: the file to write")
    a = ap.parse_args()
    run = {"defaults": defaults, "create": create, "prebuilt": prebuilt, "photos": photos, "clips": clips, "crop": crop,
           "delete": delete}[a.task](a)
    if a.save and run:
        Path(a.save).write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
