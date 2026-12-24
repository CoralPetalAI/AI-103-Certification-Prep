"""Lesson 7.1: generate Nexa Air images in Microsoft Foundry, from a text prompt and from a reference image.

With the platform's generation controls (size, quality, number, format and compression, background, streaming), the cost of
each image from its usage fields, a brand check against the brand and visual policy guide, and a look for the image's
content credentials.

Run it from the root of your fork, after `python generate_data.py` (which also downloads the media pack), with your lab
set up. Lab 7.1 in Resources/ goes through it step by step:

    python notebooks/lesson_7_1_generate_images.py quality --save quality.json        # low, medium, high
    python notebooks/lesson_7_1_generate_images.py reference --save reference.json    # from REF-04, the media pack
    python notebooks/lesson_7_1_generate_images.py check --save brand_check.json      # the brand check, gpt-5.4-mini
    python notebooks/lesson_7_1_generate_images.py icon --save icon.json              # transparent background, PNG
    python notebooks/lesson_7_1_generate_images.py stream --save stream.json          # two partial images, then the final

quality: one prompt written from the brand and visual policy guide, generated at low, medium and high quality, the
same size, as JPEG (the model also takes xhigh and max). reference: the edit endpoint with one input image (REF-04, a
plain white aircraft taxiing in snow) and a prompt that keeps its livery and moves it to a gate at dusk. check: each
image read by gpt-5.4-mini against the guide's rules for images, as strict JSON. icon: one app icon with
background="transparent", which needs PNG (JPEG has no alpha channel), and the share of its pixels that came back
fully transparent. stream: the medium banner again with stream=True and partial_images=2, printing each event as it
arrives (partial images first, then the completed one with the usage); only the final picture is saved.

You sign in with `az login`, no key in the code. Each image costs a few cents (gpt-image-2.6-flare, Global Standard;
the cost is printed from the usage fields at the list prices below); the check costs less than a cent. The model
retires on November 4, 2027 (Microsoft Learn, model retirement schedule): deploy the image model your Foundry portal
offers then, and change IMAGE_DEPLOYMENT. Images land in notebooks/out/. Keep quality.json, reference.json and those
images: Lesson 11.3 reads them.
"""
import argparse
import base64
import json
import os
import time
from pathlib import Path

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI
from PIL import Image

IMAGE_DEPLOYMENT = "gpt-image-2.6-flare"
CHAT_DEPLOYMENT = "gpt-5.4-mini"
OUT = Path(__file__).resolve().parent / "out"
MEDIA = Path("Datasets/media/images")
GUIDE = Path("Datasets/documents/engagement/brand-visual-policy.md")
SIZE = "1536x864"           # the Nexa Air app's banner: both edges multiples of 16, 16:9
# List prices, US dollars per million tokens, gpt-image-2.6-flare Global Standard (Azure Retail Prices API, East US 2,
# read 23 Dec 2026, the "Image-2.6-flare" meters) and gpt-5.4-mini Data Zone Standard (Lesson 2.2).
PRICE = {"image_out": 30.0, "text_in": 5.0, "image_in": 8.0, "mini_in": 0.825, "mini_out": 4.95}

# The prompt, written from the guide's rules 3, 4 and 6 (aircraft, people, text) and the Nexa Air look (rule 2).
PROMPT = ("Realistic photograph, wide view: a Nexa Air aircraft parked at a snowy airport gate at dawn, ground crew in "
          "winter jackets loading bags from a belt loader. The aircraft is plain white with a graphite gray tail and "
          "one copper-colored sweep across the tail. No other airline's livery, name, logo or colors. No text, "
          "letters or numbers anywhere in the image. No recognizable people and no faces in close-up.")
REFERENCE = "REF-04"        # media pack: a plain white aircraft with the Nexa Air tail, taxiing in snow
REFERENCE_PROMPT = ("Use the aircraft in this photo as the reference and keep its look exactly: plain white fuselage, "
                    "graphite gray tail, one copper sweep. Show the same aircraft parked at a gate at dusk, a jet "
                    "bridge attached, light snow on the ground. No text, letters or numbers anywhere. No people.")
ICON_PROMPT = ("A flat app icon: a suitcase in graphite gray with one copper-colored stripe, centered, on a fully "
               "transparent background. No text, letters or numbers. No shadow.")
ICON_SIZE = "1024x1024"     # square; above the model's minimum of 655,360 pixels

BRAND_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["nexa_air_tail", "other_airline_marks", "text_in_image", "recognizable_people", "watermark",
                 "on_brand", "reason"],
    "properties": {
        "nexa_air_tail": {"type": "boolean", "description": "an aircraft is shown with a graphite tail and a copper sweep"},
        "other_airline_marks": {"type": "boolean", "description": "any other airline's livery, name, logo or colors"},
        "text_in_image": {"type": "boolean", "description": "any readable text, letters or numbers"},
        "recognizable_people": {"type": "boolean", "description": "a recognizable person or a face in close-up"},
        "watermark": {"type": "boolean", "description": "a watermark or stock-agency mark"},
        "on_brand": {"type": "boolean", "description": "true only if the image breaks none of the guide's rules"},
        "reason": {"type": "string", "description": "one sentence: what you saw that decided it"},
    },
}


def client():
    """The OpenAI library on the resource's /openai/v1 route, keyless. On 23 Dec 2026 the image API answered 404 on the
    project's route (/api/projects/<project>/openai/v1), so image calls go to the resource; chat works on both."""
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    token = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
    return OpenAI(base_url=f"https://{resource}.openai.azure.com/openai/v1/", api_key=token)


def cost(u):
    """US dollars for one image call, from its usage fields."""
    d = u.get("input_tokens_details") or {}
    return round(u.get("output_tokens", 0) * PRICE["image_out"] / 1e6 + d.get("text_tokens", 0) * PRICE["text_in"] / 1e6
                 + d.get("image_tokens", 0) * PRICE["image_in"] / 1e6, 5)


def has_content_credentials(data):
    """True if the file carries a C2PA manifest (its JUMBF box is labeled 'c2pa')."""
    return b"c2pa" in data


def save_image(name, b64):
    OUT.mkdir(exist_ok=True)
    data = base64.b64decode(b64)
    (OUT / name).write_bytes(data)
    return {"file": f"out/{name}", "bytes": len(data), "content_credentials": has_content_credentials(data)}


def quality_sweep(client):
    runs = []
    for q in ("low", "medium", "high"):
        t0 = time.time()
        r = client.images.generate(model=IMAGE_DEPLOYMENT, prompt=PROMPT, size=SIZE, quality=q, n=1,
                                   output_format="jpeg", output_compression=90)
        u = r.usage.model_dump()
        runs.append({"quality": q, "seconds": round(time.time() - t0, 1), "usage": u, "usd": cost(u),
                     **save_image(f"gate-dawn-{q}.jpg", r.data[0].b64_json)})
        print(f"{q}: {u['output_tokens']} image tokens, ${cost(u):.4f}, {runs[-1]['seconds']} s")
        time.sleep(31)          # a deployment of capacity 2 takes 2 images a minute
    return {"deployment": IMAGE_DEPLOYMENT, "prompt": PROMPT, "size": SIZE, "runs": runs}


def from_reference(client):
    """The edit endpoint with one input image. No input_fidelity here: it's a control of the GPT-image-1 models, and
    gpt-image-2.6-flare refuses it with HTTP 400 (our run, 23 Dec 2026)."""
    src = MEDIA / "reference" / f"{REFERENCE}.jpg"
    t0 = time.time()
    with open(src, "rb") as f:
        r = client.images.edit(model=IMAGE_DEPLOYMENT, image=[f], prompt=REFERENCE_PROMPT, size=SIZE, quality="medium",
                               n=1, output_format="jpeg", output_compression=90)
    u = r.usage.model_dump()
    out = {"deployment": IMAGE_DEPLOYMENT, "reference": REFERENCE, "prompt": REFERENCE_PROMPT, "size": SIZE,
           "quality": "medium", "seconds": round(time.time() - t0, 1), "usage": u,
           "usd": cost(u), **save_image("gate-dusk-from-ref04.jpg", r.data[0].b64_json)}
    print(f"reference: {u['output_tokens']} image tokens out, {u['input_tokens']} in, ${cost(u):.4f}")
    return out


def transparent_icon(client):
    """background="transparent" with output_format="png": JPEG has no alpha channel, so it can't be transparent."""
    t0 = time.time()
    r = client.images.generate(model=IMAGE_DEPLOYMENT, prompt=ICON_PROMPT, size=ICON_SIZE, quality="low", n=1,
                               background="transparent", output_format="png")
    u = r.usage.model_dump()
    out = {"deployment": IMAGE_DEPLOYMENT, "prompt": ICON_PROMPT, "size": ICON_SIZE, "quality": "low",
           "background": "transparent", "output_format": "png", "seconds": round(time.time() - t0, 1), "usage": u,
           "usd": cost(u), **save_image("icon-transparent.png", r.data[0].b64_json)}
    with Image.open(OUT / "icon-transparent.png") as im:
        alpha = im.convert("RGBA").getchannel("A")
        out["mode"] = im.mode
        out["transparent_share"] = round(alpha.histogram()[0] / (im.width * im.height), 4)
    print(f"icon: {im.mode}, {out['transparent_share']:.0%} of pixels fully transparent, ${cost(u):.4f}")
    return out


def streamed(client, partial_images=2):
    """stream=True: rough versions arrive as image_generation.partial_image events while the final one renders, then
    image_generation.completed carries the final picture and the usage. The final image can arrive before every partial
    one if it finishes first. Only the final picture is saved."""
    t0, events, final = time.time(), [], None
    stream = client.images.generate(model=IMAGE_DEPLOYMENT, prompt=PROMPT, size=SIZE, quality="medium", n=1,
                                    output_format="jpeg", output_compression=90, stream=True,
                                    partial_images=partial_images)
    for e in stream:
        events.append({"type": e.type, "seconds": round(time.time() - t0, 1),
                       **({"partial_image_index": e.partial_image_index} if e.type.endswith("partial_image") else {})})
        print(events[-1])
        if e.type.endswith("completed"):
            final = e
    u = final.usage.model_dump() if getattr(final, "usage", None) else {}
    out = {"deployment": IMAGE_DEPLOYMENT, "prompt": PROMPT, "size": SIZE, "quality": "medium", "stream": True,
           "partial_images": partial_images, "events": events, "seconds": round(time.time() - t0, 1), "usage": u,
           "usd": cost(u), **save_image("stream-gate-dawn-medium.jpg", final.b64_json)}
    print(f"stream: {sum(e['type'].endswith('partial_image') for e in events)} partial images, then the final; "
          f"${cost(u):.4f}")
    return out


def brand_check(client, path):
    url = "data:image/jpeg;base64," + base64.b64encode(Path(path).read_bytes()).decode()
    rules = GUIDE.read_text(encoding="utf-8")
    r = client.responses.create(
        model=CHAT_DEPLOYMENT, reasoning={"effort": "none"},
        instructions="You check images for Nexa Air's brand team against its brand and visual policy guide:\n" + rules,
        input=[{"role": "user", "content": [
            {"type": "input_text", "text": "Check this image against the guide's rules for images."},
            {"type": "input_image", "image_url": url, "detail": "high"}]}],
        text={"format": {"type": "json_schema", "name": "brand_check", "strict": True, "schema": BRAND_SCHEMA}})
    u = r.usage
    return {"image": str(path), **json.loads(r.output_text), "input_tokens": u.input_tokens,
            "output_tokens": u.output_tokens}


def check_all(client):
    files = sorted(OUT.glob("gate-*.jpg")) + [MEDIA / "reference" / f"{REFERENCE}.jpg"]
    checks = []
    for p in files:
        checks.append(brand_check(client, p))
        print(p.name, "on brand" if checks[-1]["on_brand"] else "OFF BRAND", "·", checks[-1]["reason"])
    return {"deployment": CHAT_DEPLOYMENT, "checks": checks}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["quality", "reference", "check", "icon", "stream"])
    ap.add_argument("--save")
    a = ap.parse_args()
    run = {"quality": quality_sweep, "reference": from_reference, "check": check_all, "icon": transparent_icon,
           "stream": streamed}[a.task](client())
    if a.save:
        Path(a.save).write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
