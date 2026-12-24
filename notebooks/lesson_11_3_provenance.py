"""Lesson 11.3: provenance metadata on Nexa Air's generated pictures: read what their content credentials say, keep a
provenance record beside each file, and (with Azure) verify them with the Content Provenance Detection API.

Run it from the root of your fork, after Lab 7.1: it needs quality.json, reference.json and the four pictures in notebooks/out/.
Lab 11.3 in Resources/ goes through it step by step:

    python notebooks/lesson_11_3_provenance.py read --save provenance.json      # no Azure call, no cost
    python notebooks/lesson_11_3_provenance.py detect --endpoint https://<name>.cognitiveservices.azure.com --account <your-storage> --save provenance_detect.json

read    Lab 7.1's four pictures: the C2PA manifest's actions, as written in the file (CBOR inside the JPEG's APP11
        segments), parsed with the standard library. Reading is not verifying: the signature is checked by `detect`.
        Also makes a stripped copy of one picture (its APP11 segments removed, pixels untouched), the way many apps
        and sites re-save an upload, and keeps a provenance record for all five: the file's hash, the deployment, the
        prompt, the quality, when it was made, and the trace id when the call was traced (Lab 7.1's weren't).
detect  Verifies them with the Content Provenance Detection API (preview, part of Azure AI Content Safety, free;
        https://learn.microsoft.com/azure/foundry/responsible-ai/content-safety/how-to-provenance-detection). The API reads each
        file from Blob Storage, from a container called provenance, with your Foundry resource's own identity. The lab makes the
        container, uploads the five pictures, and gives the identity its role. One request per file; the API answers with an
        operation id, and we poll it until it succeeds or fails.

--save writes the file next to this script, in notebooks/.
"""
import argparse
import hashlib
import json
import struct
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Lesson 7.1's pictures and saved runs: in your fork, notebooks/out/, and quality.json and reference.json in the root
LESSON_7_1 = HERE.parent / "Lesson 7.1"
PICTURES, RUNS = (LESSON_7_1 / "out", LESSON_7_1) if LESSON_7_1.exists() else (HERE / "out", HERE.parent)
FILES = ["gate-dawn-low.jpg", "gate-dawn-medium.jpg", "gate-dawn-high.jpg", "gate-dusk-from-ref04.jpg"]
STRIP = "gate-dawn-medium.jpg"
API_VERSION = "2026-07-01-preview"


# ---- a small CBOR reader (RFC 8949): enough for a C2PA assertion
def cbor(b, i=0):
    head = b[i]
    major, info, i = head >> 5, head & 31, i + 1
    if info < 24:
        n = info
    elif info in (24, 25, 26, 27):
        size = 1 << (info - 24)
        n, i = int.from_bytes(b[i:i + size], "big"), i + size
    elif info == 31:
        n = None                                            # indefinite length, ends with 0xff
    else:
        raise ValueError(f"CBOR info {info}")
    if major == 0:
        return n, i
    if major == 1:
        return -1 - n, i
    if major in (2, 3):
        raw = b[i:i + n]
        return (raw.decode("utf-8") if major == 3 else raw.hex()), i + n
    if major == 4:
        out = []
        while (n is None and b[i] != 0xFF) or (n is not None and len(out) < n):
            v, i = cbor(b, i)
            out.append(v)
        return out, i + (1 if n is None else 0)
    if major == 5:
        out = {}
        while (n is None and b[i] != 0xFF) or (n is not None and len(out) < n):
            k, i = cbor(b, i)
            out[k], i = cbor(b, i)
        return out, i + (1 if n is None else 0)
    if major == 6:
        return cbor(b, i)                                   # a tag: keep the tagged value
    return {20: False, 21: True, 22: None}.get(info, n), i


def app11(data):
    """The JPEG's APP11 segments (where C2PA keeps its JUMBF boxes), as (start, end) byte ranges."""
    out, i = [], 2
    while i < len(data) and data[i] == 0xFF and data[i + 1] != 0xDA:  # stop at the image data (SOS)
        size = struct.unpack(">H", data[i + 2:i + 4])[0]
        if data[i + 1] == 0xEB:
            out.append((i, i + 2 + size))
        i += 2 + size
    return out


# ---- read: what the credentials say
def read(path):
    data = path.read_bytes()
    segs = app11(data)
    if not segs:
        return {"file": path.name, "c2pa": False}
    box = data.find(b"c2pa.actions")
    actions = cbor(data, data.find(b"cbor", box) + 4)[0]["actions"] if box > 0 else []
    return {"file": path.name, "c2pa": True, "app11_segments": len(segs),
            "signature": b"c2pa.signature" in data,
            "actions": [{"action": a["action"], "when": a.get("when"),
                         "software_agent": (a.get("softwareAgent") or {}).get("name"),
                         "digital_source_type": (a.get("digitalSourceType") or "").rsplit("/", 1)[-1] or None,
                         "description": a.get("description")} for a in actions]}


# ---- strip: a copy without its APP11 segments, the pixels untouched
def strip(src, dst):
    data = src.read_bytes()
    keep, last = bytearray(), 0
    for start, end in app11(data):
        keep += data[last:start]
        last = end
    keep += data[last:]
    dst.parent.mkdir(exist_ok=True)
    dst.write_bytes(bytes(keep))
    return dst


# ---- record: our own provenance record, beside each file
def generation_runs():
    missing = [p for p in [RUNS / "quality.json", RUNS / "reference.json", *(PICTURES / f for f in FILES)] if not p.exists()]
    if missing:
        raise SystemExit(f"{missing[0].name} not found: run Lesson 7.1's lab first (its quality and reference tasks, with --save)")
    quality = json.loads((RUNS / "quality.json").read_text(encoding="utf-8"))
    runs = {Path(r["file"]).name: {"deployment": quality["deployment"], "prompt": quality["prompt"],
                                   "quality": r["quality"], "size": quality["size"]} for r in quality["runs"]}
    ref = json.loads((RUNS / "reference.json").read_text(encoding="utf-8"))
    runs[Path(ref["file"]).name] = {"deployment": ref["deployment"], "prompt": ref["prompt"], "quality": ref["quality"],
                                    "size": ref["size"], "reference_image": ref["reference"]}
    return runs


def record(path, credentials, runs, derived_from=None, source_credentials=None):
    source = derived_from or path.name
    made = (source_credentials or credentials).get("actions", [])     # a copy keeps its source's record
    created = next((a["when"] for a in made if a["action"] == "c2pa.created"), None)
    return {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size,
            **runs[source], "created_utc": created, "trace_id": None,
            "derived_from": derived_from, "content_credentials": credentials["c2pa"],
            "note": "Lesson 7.1 didn't trace its image calls: no trace id" if not derived_from
            else f"a copy of {derived_from} with its APP11 segments removed; the manifest is gone, the record isn't"}


# ---- detect: what the Content Provenance Detection API verifies
def call(method, url, token, body=None, tries=8):
    """One request; a 429 waits for Retry-After and repeats the same request (it never skips it)."""
    import requests                     # comes with azure-identity (through azure-core)
    for _ in range(tries):
        r = requests.request(method, url, json=body, timeout=60, headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 429:
            break
        time.sleep(float(r.headers.get("Retry-After", 2)) + 1)
    return r.status_code, (r.json() if r.content else {})


def detect(endpoint, blob_uri, token, wait_s=120):
    base = endpoint.rstrip("/") + "/contentsafety/provenance"
    status, sent = call("POST", f"{base}:detect?api-version={API_VERSION}", token, {"content": {"uri": blob_uri}})
    if status >= 400:
        return {"http_status": status, "error": sent.get("error")}
    deadline = time.time() + wait_s
    while True:
        time.sleep(5)
        _, op = call("GET", f"{base}/operations/{sent['id']}?api-version={API_VERSION}", token)
        if op.get("status") not in ("NotStarted", "Running") or time.time() > deadline:
            return {"http_status": status, "status": op.get("status"), "outcome": (op.get("result") or {}).get("outcome"),
                    "results": (op.get("result") or {}).get("results", []), "error": op.get("error")}


def detect_all(endpoint, account, container="provenance"):
    from azure.identity import DefaultAzureCredential
    token = DefaultAzureCredential().get_token("https://cognitiveservices.azure.com/.default").token
    files = FILES + [STRIP.replace(".jpg", "-stripped.jpg")]
    return {"api_version": API_VERSION, "container": container,
            "detect": [{"file": f, **detect(endpoint, f"https://{account}.blob.core.windows.net/{container}/{f}", token)}
                       for f in files]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["read", "detect"])
    ap.add_argument("--endpoint", help="detect: https://<resource>.cognitiveservices.azure.com")
    ap.add_argument("--account", help="detect: the storage account holding the container")
    ap.add_argument("--save")
    args = ap.parse_args()
    if args.step == "detect":
        out = detect_all(args.endpoint, args.account)
        for d in out["detect"]:
            print(d["file"], d.get("status"), d.get("outcome"), [r.get("type") for r in d.get("results", [])], d.get("error"))
        if args.save:
            (HERE / args.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    out = read_all()
    for c in out["read"]:
        print(c["file"], "C2PA" if c["c2pa"] else "no C2PA", [(a["action"], a["software_agent"], a["when"])
                                                               for a in c.get("actions", [])])
    if args.save:
        (HERE / args.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def read_all():
    runs = generation_runs()
    files = [PICTURES / f for f in FILES]
    stripped = strip(PICTURES / STRIP, HERE / "out" / STRIP.replace(".jpg", "-stripped.jpg"))
    creds = [read(p) for p in files] + [read(stripped)]
    records = [record(p, c, runs) for p, c in zip(files, creds)] + [record(stripped, creds[-1], runs, STRIP, creds[FILES.index(STRIP)])]
    return {"read": creds, "record": records}


if __name__ == "__main__":
    main()
