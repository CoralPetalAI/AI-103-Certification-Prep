"""Lesson 7.3: generate Nexa Air video clips with a model in Microsoft Foundry, then cut, join and re-time clips.

Each clip is an asynchronous job you submit, poll and download: from a text prompt, from a picture, or from the last
frame of another clip. `cut` uses ffmpeg on your own machine: no Azure, no model, no cost.

Run it from the root of your fork, after `python generate_data.py` (which also downloads the media pack), with ffmpeg on
your PATH. Lab 7.3 in Resources/ goes through it step by step, and has a way without a video model, too:

    python notebooks/lesson_7_3_make_video.py cut --save cut.json              # ffmpeg only, no Azure
    python notebooks/lesson_7_3_make_video.py text --save text.json            # text to video        (video model)
    python notebooks/lesson_7_3_make_video.py image --save image.json          # from a picture       (video model)
    python notebooks/lesson_7_3_make_video.py extend --save extend.json        # from a last frame    (video model)

`image` starts from the first frame of the media pack's CLIP-6, `extend` from the last frame of its CLIP-4. For your
own, add --picture <file or https link> (image) or --clip <file> (extend: a clip that carries no content credential),
and --prompt "<what moves>".

`image` and `extend` send the picture inside the request, as a data URI. We ran `image` on LTX once, on December 26, 2026,
at 720p; `extend` hasn't run on LTX yet. If LTX refuses an inline picture, pass an https link (fal's docs: links work
with every model): put the picture where the model can open it, such as a storage link that expires soon, then run
`image --picture "<https link>" --prompt "<what moves>"`.

The video model. Sora 2, the video model in Microsoft's AI-103 study guide era, retired from Foundry in 2026
(Microsoft Learn, "Retired Foundry Models"). Foundry's video models today are fal's (public preview: Kling v3 Pro, LTX
v2.5 Fast and Pro, MiniMax H3 Max and Max Turbo), which run outside Microsoft's facilities under fal's terms of
service: Microsoft's Product Terms, its Data Protection Addendum and its certifications don't apply to them (Learn,
"Fal models on Microsoft Foundry (preview)").

An owner or contributor on your subscription registers the preview feature (`az feature register --namespace
Microsoft.CognitiveServices --name Fal.EnableDeploy`, then `az provider register -n Microsoft.CognitiveServices`),
then you deploy a model, in the Foundry portal or with `az cognitiveservices account deployment create -g
<your-resource-group> -n <your-resource> --deployment-name LTX-2.5-Fast --model-name Fal-LTX-2.5-Fast --model-version
2026-11-02 --model-format fal.ai --sku-name GlobalStandard --sku-capacity 1` (one request a minute: leave a minute
between two jobs).

So send nothing you wouldn't hand to another company. These prompts are made up, and the two stills are frames of
clips our scripts built from AI-generated pictures: no real aircraft, no real people. Send a client's picture only
when you're cleared to.

This script calls LTX v2.5 Fast (text and image to video; Global Standard PayGo) at 1080p for 6 seconds, its shortest
clip, 24 frames a second, sound off: $0.13 a second, about $0.78 a clip (Azure Retail Prices API, East US 2, read
December 23, 2026). Change MODEL_ROUTE, VARIANT, DEPLOYMENT and PRICE_PER_SECOND for another model. Each task submits
ONE job and never re-submits it (a job is billed); the request ID is saved first, in out/<clip>.request.json. Clips
land in out/ next to the saved runs.

The model's license (LTX-2.x Community License) asks two things of you: say that the video is AI-generated wherever
you show it, and never remove a watermark or a content credential. A cut, a join, a re-save or a frame grab with
ffmpeg writes a new file without the credential. So the script saves each clip exactly as it came, lists what it
carries (provenance()), and never edits it or takes a frame from it: `cut` practices on the media pack's clips, and
`extend` stops on a clip with a credential. Check that clip's license first, or start the next job from a picture you
own (`image --picture`). Either way you get a second file, to play after the first. Watch every clip from start to
finish, and before you publish one, read the provider's and the model's terms on outputs.
"""
import argparse
import base64
import hashlib
import json
import mimetypes
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from azure.identity import DefaultAzureCredential

MODEL, MODEL_VERSION = "Fal-LTX-2.5-Fast", "2026-11-02"
MODEL_ROUTE, VARIANT = "lightricks/ltx-2.5", "fast"     # under /providers/falai/v1/ on your Foundry resource
DEPLOYMENT = "LTX-2.5-Fast"             # your deployment's name
RESOLUTION, SECONDS, FPS = "1080p", 6, 24
PRICE_PER_SECOND = 0.13                 # LTX v2.5 Fast, 1080p (text or image to video)
SETTINGS = {"duration": SECONDS, "resolution": RESOLUTION, "aspect_ratio": "16:9", "fps": FPS, "generate_audio": False}
OUT = Path(__file__).resolve().parent / "out"
MEDIA = Path("Datasets/media")
CREDENTIAL = DefaultAzureCredential()

TEXT_PROMPT = ("Realistic video, medium shot of an airport ramp at dusk in light snow: a plain white belt loader "
               "carries suitcases up and out of the frame. Behind it, a row of gray bag carts stands on wet concrete "
               "under tall ramp lights. Slow push in. No aircraft, no people, no text, letters or logos anywhere.")
# what moves, and nothing else: the picture already shows the rest (CLIP-6's first frame, CLIP-4's last frame)
IMAGE_PROMPT = ("The camera holds still. Light snow starts to fall and settles on the concrete, and the belt of the "
                "belt loader starts to move up toward the open hold. Keep the aircraft exactly as it is. No people, "
                "no text, letters or logos.")
EXTEND_PROMPT = ("Continue from this frame: light snow starts to fall, and the aircraft rolls slowly forward. The "
                 "camera holds still. Keep the aircraft exactly as it is. No people, no text, letters or logos.")


def base_url():
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    return f"https://{resource}.services.ai.azure.com/providers/falai/v1/{MODEL_ROUTE}"


def headers():
    tok = CREDENTIAL.get_token("https://cognitiveservices.azure.com/.default").token
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def probe(path):
    """Duration (seconds), size and frame rate of a video file, from ffprobe."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return {"seconds": round(float(j["format"]["duration"]), 2), "width": s["width"], "height": s["height"],
            "fps": round(int(num) / int(den), 2)}


def get_json(url, tries=12):
    """A status or result read. Reads are free, so a failed read is retried; the job itself is never re-sent."""
    for n in range(tries):
        try:
            r = requests.get(url, headers=headers(), timeout=60)
            r.raise_for_status()
            return r.json()
        except Exception as e:                # a network blip, an expired token, a half-read body
            if n == tries - 1:
                raise
            print(f"  read failed ({type(e).__name__}), trying again in 10 s", flush=True)
            time.sleep(10)


def download(url):
    """Send your Azure token only to an Azure host; a signed link on another host needs none."""
    host = urlparse(url).hostname or ""
    auth = headers() if host.endswith(".azure.com") else {}
    r = requests.get(url, headers=auth, timeout=300)
    r.raise_for_status()
    return r.content


def provenance(path):
    """What marks the file as AI-made: a content credential (C2PA, stored in a JUMBF box) or a tag. Read only."""
    data = Path(path).read_bytes()
    marks = [m.decode() for m in (b"c2pa", b"jumb", b"trainedAlgorithmicMedia", b"SynthID", b"AIGC") if m in data]
    boxes, at = [], 0
    while at + 8 <= len(data):                # the MP4's top-level boxes: a credential sits in its own "uuid" box
        size, kind = int.from_bytes(data[at:at + 4], "big"), data[at + 4:at + 8].decode("latin-1")
        size = int.from_bytes(data[at + 8:at + 16], "big") if size == 1 else size or len(data) - at
        boxes.append(kind)
        at += max(size, 8)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags:stream=codec_type:stream_tags", "-of",
                          "json", str(path)], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    return {"credential_marks": marks, "boxes": boxes, "format_tags": j["format"].get("tags", {}),
            "streams": [{"type": s["codec_type"], "tags": s.get("tags", {})} for s in j["streams"]]}


def editable(path):
    """Never edit a credential away: ffmpeg writes a new file without it, so stop and keep the original whole."""
    marks = provenance(path)["credential_marks"]
    if marks:
        raise SystemExit(f"{path} carries {marks}: keep it whole. Edit a clip that carries none, or start a new job from "
                         "a picture you own: image --picture <file> --prompt \"<what moves>\"")
    return str(path)


def job(kind, body, name):
    """Submit one generation job, poll it until it completes, download the clip."""
    t0 = time.time()
    route = f"{kind}/{VARIANT}"
    r = requests.post(f"{base_url()}/{route}", headers=headers(), json={"model": DEPLOYMENT, **body}, timeout=120)
    if not r.ok:                              # refused at submit: no job was created, nothing to pay
        raise SystemExit(f"{route}: HTTP {r.status_code}: {r.text[:600]}")
    rid = r.json()["request_id"]
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.request.json").write_text(json.dumps({"request_id": rid, "route": route}) + "\n")
    return collect(rid, route, body, name, t0)


def collect(rid, route, body, name, t0):
    """Poll a submitted job and save its clip exactly as the model returned it."""
    statuses, polls = [], 0
    while True:
        time.sleep(5)
        polls += 1
        s = get_json(f"{base_url()}/requests/{rid}/status")["status"]
        if not statuses or statuses[-1] != s:
            statuses.append(s)
            print(f"  {round(time.time() - t0)} s: {s}", flush=True)
        if s in ("COMPLETED", "FAILED", "ERROR"):
            break
    waited = round(time.time() - t0, 1)
    if s != "COMPLETED":
        return {"request_id": rid, "statuses": statuses, "waited_seconds": waited}
    result = get_json(f"{base_url()}/requests/{rid}")
    data = download(result["video"]["url"])
    (OUT / f"{name}.mp4").write_bytes(data)
    clip, prov = probe(OUT / f"{name}.mp4"), provenance(OUT / f"{name}.mp4")
    return {"request_id": rid, "model": MODEL, "model_version": MODEL_VERSION, "deployment": DEPLOYMENT, "route": route,
            "body": {k: v for k, v in body.items() if k != "image_url"}, "statuses": statuses, "polls": polls,
            "waited_seconds": waited, "file": f"out/{name}.mp4", "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), **clip, "usd": round(clip["seconds"] * PRICE_PER_SECOND, 3),
            "content_credentials": bool(prov["credential_marks"]), "provenance": prov}


def data_uri(path):
    """The picture inside the request. An https link goes as it is: the model opens it."""
    if str(path).startswith("https://"):
        return str(path)
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def text(_):
    return job("text-to-video", {"prompt": TEXT_PROMPT, **SETTINGS}, "text-clip")


def image(a):
    """Image to video: the picture becomes frame one, so the prompt says only what moves. Your own picture is sent as
    it is; without one, the still is the first frame of the media pack's CLIP-6."""
    picture = a.picture
    if not picture:
        picture = OUT / "first-frame.png"
        first_frame(MEDIA / "clips/CLIP-6.mp4", picture)
    run = job("image-to-video", {"prompt": a.prompt or IMAGE_PROMPT, "image_url": data_uri(picture), **SETTINGS},
              "picture-clip")
    return {"first_frame": str(picture).split("?")[0], **run}      # a link's access key stays out of the record


def extend(a):
    """Edit by extension: a clip's last frame becomes the first frame of a new job. You get a second file: play it
    after the first."""
    src, png = Path(a.clip or MEDIA / "clips/CLIP-4.mp4"), OUT / "last-frame.png"
    last_frame(src, png)
    run = job("image-to-video", {"prompt": a.prompt or EXTEND_PROMPT, "image_url": data_uri(png), **SETTINGS},
              "next-clip")
    return {"from": str(src), "last_frame": str(png), **run}


def first_frame(video, png):
    png.parent.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", editable(video), "-frames:v", "1",
                    str(png)], check=True)


def last_frame(video, png):
    """Reads the last tenth of a second and keeps overwriting one picture, so the last frame is the one that stays."""
    png.parent.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-sseof", "-0.1", "-i", editable(video), "-update", "1",
                    str(png)], check=True)


def concat(parts, out, fps=24, size="1280:720"):
    """Join clips: scale each to one size and frame rate, drop audio, encode once."""
    inputs = sum((["-i", str(p)] for p in parts), [])
    chains = "".join(f"[{i}:v]scale={size}:force_original_aspect_ratio=decrease,pad={size}:(ow-iw)/2:(oh-ih)/2,"
                     f"fps={fps},setsar=1[v{i}];" for i in range(len(parts)))
    joins = "".join(f"[v{i}]" for i in range(len(parts)))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex",
                    f"{chains}{joins}concat=n={len(parts)}:v=1:a=0[out]", "-map", "[out]", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "20", str(out)], check=True)


def trim(src, start, end, out):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(start), "-to", str(end), "-i", editable(src),
                    "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)], check=True)


def retime(src, speed, out):
    """Play a clip faster (2 = twice as fast) or slower (0.5): each frame gets a new time stamp. Same picture size."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", editable(src), "-an", "-vf",
                    f"setpts=PTS/{speed},fps=24", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)],
                   check=True)


def cut(_):
    """Post-production on the media pack's clips: CLIP-1's opening, then the second shot of CLIP-4, joined; then that
    second shot again, re-timed to double speed."""
    OUT.mkdir(exist_ok=True)
    a, b = MEDIA / "clips/CLIP-1.mp4", MEDIA / "clips/CLIP-4.mp4"
    trim(a, 0, 4, OUT / "clip1-open.mp4")
    trim(b, 16, 24, OUT / "clip4-shot2.mp4")
    concat([OUT / "clip1-open.mp4", OUT / "clip4-shot2.mp4"], OUT / "winter-reel.mp4")
    retime(OUT / "clip4-shot2.mp4", 2, OUT / "clip4-fast.mp4")
    return {"sources": {"CLIP-1": probe(a), "CLIP-4": probe(b)},
            "cuts": [{"from": "CLIP-1", "start": 0, "end": 4, **probe(OUT / "clip1-open.mp4")},
                     {"from": "CLIP-4", "start": 16, "end": 24, **probe(OUT / "clip4-shot2.mp4")}],
            "reel": {"file": "out/winter-reel.mp4", **probe(OUT / "winter-reel.mp4"),
                     "content_credentials": b"c2pa" in (OUT / "winter-reel.mp4").read_bytes()},
            "retimed": {"from": "out/clip4-shot2.mp4", "speed": 2,
                        "before_seconds": probe(OUT / "clip4-shot2.mp4")["seconds"],
                        "file": "out/clip4-fast.mp4", **probe(OUT / "clip4-fast.mp4")}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["cut", "text", "image", "extend"])
    ap.add_argument("--picture", help="image: your own picture, a file or an https link, as frame one (with --prompt)")
    ap.add_argument("--clip",
                    help="extend: your own clip, without a content credential, to continue (with --prompt)")
    ap.add_argument("--prompt", help="image, extend: what moves, in your own words")
    ap.add_argument("--save")
    a = ap.parse_args()
    if (a.picture or a.clip) and not a.prompt:
        ap.error("your own picture or clip needs its own --prompt: say what moves in it")
    run = {"cut": cut, "text": text, "image": image, "extend": extend}[a.task](a)
    print(json.dumps(run, indent=1))
    if a.save:
        Path(a.save).write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
