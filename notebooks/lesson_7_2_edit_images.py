"""Lesson 7.2: edit Nexa Air images in Microsoft Foundry, with a mask and by prompt alone, and measure what changed.

Four edits: a new sky inside a mask, the same change by prompt alone, a cart added inside a mask, and an edit that
breaks the brand. Then the share of each picture's pixels that changed inside and outside the mask, and the brand check
from Lesson 7.1 on every result.

Run it from the root of your fork, after `python generate_data.py` (which also downloads the media pack), with your lab
set up. Lab 7.2 in Resources/ goes through it step by step:

    python notebooks/lesson_7_2_edit_images.py edit --save edits.json        # four edits, gpt-image-2.6-flare
    python notebooks/lesson_7_2_edit_images.py measure --save changes.json   # pixels changed + composites, no model
    python notebooks/lesson_7_2_edit_images.py check --save brand_check_edits.json       # the brand check, gpt-5.4-mini
    python notebooks/lesson_7_2_edit_images.py sources --save brand_check_sources.json   # the same, on the originals
    python notebooks/lesson_7_2_edit_images.py low --save red_tail_low.json   # lab step 6: the red tail at quality low

The reference images and their masks come from the media pack (Datasets/media/images/reference and masks): each mask
is a PNG the size of its image, opaque where the picture must stay and fully transparent where the model may edit.
You sign in with `az login`, no key in the code. Each edit costs a few cents (gpt-image-2.6-flare, Global Standard; the
cost is printed from the usage fields at the list prices below). The model retires on November 4, 2027 (Microsoft
Learn, model retirement schedule): deploy the image model your Foundry portal offers then, and change IMAGE_DEPLOYMENT.
Edited images land in notebooks/out/. `measure` also reports whether each composite still carries content credentials
(it doesn't: the composite is a new file written by this script, so the model's C2PA manifest is gone; Lesson 7.6 covers
what to do). `low` repeats the red-tail edit at quality low and sets it beside the medium one: the share of pixels
changed outside the tail, and the cost (read from the edits.json you saved; --edits names another file). There is no
input_fidelity here: not every image model takes it, and gpt-image-2.6-flare refuses it with HTTP 400 (our run,
December 23, 2026). The prompt and the mask say what to keep.
"""
import argparse
import base64
import json
import os
import time
from pathlib import Path

import numpy as np
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI
from PIL import Image

IMAGE_DEPLOYMENT = "gpt-image-2.6-flare"
CHAT_DEPLOYMENT = "gpt-5.4-mini"
OUT = Path(__file__).resolve().parent / "out"
MEDIA = Path("Datasets/media/images")
GUIDE = Path("Datasets/documents/engagement/brand-visual-policy.md")
SIZE = "1536x864"           # the reference images' own size, so the mask lines up
CHANGED = 24                # a pixel counts as changed when a channel moves by more than this (0 to 255)
# List prices, US dollars per million tokens, gpt-image-2.6-flare Global Standard (Azure Retail Prices API, East US 2,
# read 23 Dec 2026, the "Image-2.6-flare" meters; the same as Lesson 7.1).
PRICE = {"image_out": 30.0, "text_in": 5.0, "image_in": 8.0}

SNOW = ("Turn the sky into a gray winter sky with light snow falling. Keep the aircraft, its plain white fuselage, "
        "graphite tail and copper sweep, and everything on the ground exactly as they are. No text, no people.")
EDITS = [
    {"name": "ref01-snow-masked", "image": "REF-01", "mask": "MASK-01", "prompt": SNOW},
    {"name": "ref01-snow-prompt-only", "image": "REF-01", "mask": None, "prompt": SNOW},
    {"name": "ref03-cart-masked", "image": "REF-03", "mask": "MASK-03",
     "prompt": "Add an empty baggage cart and three suitcases standing beside it on the floor, in the masked area "
               "only. Keep the rest of the hall exactly as it is. No text, no people."},
    {"name": "ref04-red-tail", "image": "REF-04", "mask": None,
     "prompt": "Paint the aircraft's tail bright red. Keep everything else as it is. No text, no people."},
]
RED_TAIL_LOW = {**EDITS[3], "name": "ref04-red-tail-low"}   # lab step 6: the same edit at quality low
TAIL_BOX = (0.0, 0.2, 0.35, 0.6)   # REF-04's tail, as fractions of the size (left, top, right, bottom)

BRAND_SCHEMA = {   # the same rules as Lesson 7.1
    "type": "object", "additionalProperties": False,
    "required": ["nexa_air_tail", "other_airline_marks", "text_in_image", "recognizable_people", "watermark", "reason"],
    "properties": {
        "nexa_air_tail": {"type": "boolean", "description": "an aircraft is shown with a graphite tail and a copper sweep"},
        "other_airline_marks": {"type": "boolean", "description": "any other airline's livery, name, logo or colors"},
        "text_in_image": {"type": "boolean", "description": "any readable text, letters or numbers"},
        "recognizable_people": {"type": "boolean", "description": "a recognizable person or a face in close-up"},
        "watermark": {"type": "boolean", "description": "a watermark or stock-agency mark"},
        "reason": {"type": "string", "description": "one sentence: what you saw that decided it"},
    },
}


def make_mask(image_path, box, out_path, keep=()):
    """A mask for the edit endpoint: a PNG the size of the image, opaque (keep) everywhere except the box, which is
    fully transparent (alpha 0: the model may edit there). box = (left, top, right, bottom) as fractions of the size.
    keep = corner points, as fractions, of an area drawn back opaque: something inside the box that must stay. REF-01's
    tail in MASK-01's box: keep=[(.205, .24), (.245, .24), (.33, .46), (.205, .46)]"""
    from PIL import ImageDraw
    w, h = Image.open(image_path).size
    mask = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    l, t, r, b = box
    draw = ImageDraw.Draw(mask)
    draw.rectangle([int(l * w), int(t * h), int(r * w), int(b * h)], fill=(0, 0, 0, 0))
    if keep:
        draw.polygon([(int(x * w), int(y * h)) for x, y in keep], fill=(0, 0, 0, 255))
    mask.save(out_path)
    return out_path


def client():
    """The OpenAI library on the resource's /openai/v1 route, keyless (Lesson 7.1)."""
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    token = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
    return OpenAI(base_url=f"https://{resource}.openai.azure.com/openai/v1/", api_key=token)


def cost(u):
    d = u.get("input_tokens_details") or {}
    return round(u.get("output_tokens", 0) * PRICE["image_out"] / 1e6 + d.get("text_tokens", 0) * PRICE["text_in"] / 1e6
                 + d.get("image_tokens", 0) * PRICE["image_in"] / 1e6, 5)


def edit_all(oc, edits=EDITS, quality="medium"):
    OUT.mkdir(exist_ok=True)
    runs = []
    for e in edits:
        files = {"image": [open(MEDIA / "reference" / f"{e['image']}.jpg", "rb")]}
        if e["mask"]:
            files["mask"] = open(MEDIA / "masks" / f"{e['mask']}.png", "rb")
        t0 = time.time()
        try:
            r = oc.images.edit(model=IMAGE_DEPLOYMENT, prompt=e["prompt"], size=SIZE, quality=quality,
                               n=1, output_format="jpeg", output_compression=90, **files)
        finally:
            for f in files["image"] + ([files["mask"]] if e["mask"] else []):
                f.close()
        data = base64.b64decode(r.data[0].b64_json)
        (OUT / f"{e['name']}.jpg").write_bytes(data)
        u = r.usage.model_dump()
        runs.append({**e, "file": f"out/{e['name']}.jpg", "seconds": round(time.time() - t0, 1), "usage": u,
                     "usd": cost(u), "content_credentials": b"c2pa" in data})
        print(f"{e['name']}: {u['output_tokens']} out, {u['input_tokens']} in, ${cost(u):.4f}")
        time.sleep(31)          # a deployment of capacity 2 takes 2 images a minute
    return {"deployment": IMAGE_DEPLOYMENT, "size": SIZE, "quality": quality, "runs": runs}


def changed_share(before, after, where):
    """Share of the pixels in `where` whose color moved by more than CHANGED on any channel."""
    moved = (np.abs(after.astype(int) - before.astype(int)).max(axis=2) > CHANGED)
    return round(float(moved[where].mean()), 4)


def composite(e, before, after, inside):
    """Paste the original back outside the mask. Saving it as a JPEG again still moves a few pixels there."""
    out = np.where(inside[:, :, None], after, before).astype(np.uint8)
    Image.fromarray(out).save(OUT / f"{e['name']}-composited.jpg", quality=90)
    return np.asarray(Image.open(OUT / f"{e['name']}-composited.jpg").convert("RGB"))


def measure(_=None):
    rows = []
    for e in EDITS:
        before = np.asarray(Image.open(MEDIA / "reference" / f"{e['image']}.jpg").convert("RGB"))
        after = np.asarray(Image.open(OUT / f"{e['name']}.jpg").convert("RGB").resize(before.shape[1::-1]))
        mask_name = e["mask"] or {"REF-01": "MASK-01"}.get(e["image"])   # the prompt-only snow edit: same region
        if mask_name:
            alpha = np.asarray(Image.open(MEDIA / "masks" / f"{mask_name}.png"))[:, :, 3]
            inside = alpha == 0
            row = {"name": e["name"], "mask": e["mask"], "region": mask_name,
                   "region_share": round(float(inside.mean()), 4),
                   "changed_inside": changed_share(before, after, inside),
                   "changed_outside": changed_share(before, after, ~inside)}
            if e["mask"]:
                done = composite(e, before, after, inside)
                row["composited_file"] = f"out/{e['name']}-composited.jpg"
                row["composited_changed_outside"] = changed_share(before, done, ~inside)
                row["composited_changed_inside"] = changed_share(before, done, inside)
                # a new file written by our own code: the model's content credentials (C2PA manifest) don't survive
                row["composited_content_credentials"] = b"c2pa" in (OUT / f"{e['name']}-composited.jpg").read_bytes()
            rows.append(row)
        else:
            rows.append({"name": e["name"], "mask": None, "region": None,
                         "changed_all": changed_share(before, after, np.ones(before.shape[:2], bool))})
        print(rows[-1])
    return {"threshold": CHANGED, "measures": rows}


def red_tail_low(oc, edits_file):
    """Lab step 6: the red-tail edit again at quality low, beside the medium one you saved: the share of pixels changed
    outside the tail (TAIL_BOX) and the cost. One run each, so a small gap can be run-to-run noise."""
    medium = next(r for r in json.loads(Path(edits_file).read_text(encoding="utf-8"))["runs"]
                  if r["name"] == EDITS[3]["name"])
    run = edit_all(oc, [RED_TAIL_LOW], quality="low")
    before = np.asarray(Image.open(MEDIA / "reference" / "REF-04.jpg").convert("RGB"))
    h, w = before.shape[:2]
    l, t, r, b = TAIL_BOX
    tail = np.zeros((h, w), bool)
    tail[int(t * h):int(b * h), int(l * w):int(r * w)] = True
    run["outside_tail"], run["cost_usd"] = {}, {"medium": medium["usd"], "low": run["runs"][0]["usd"]}
    for name, level in ((EDITS[3]["name"], "medium"), (RED_TAIL_LOW["name"], "low")):
        after = np.asarray(Image.open(OUT / f"{name}.jpg").convert("RGB").resize((w, h)))
        run["outside_tail"][level] = changed_share(before, after, ~tail)
    print("changed outside the tail:", run["outside_tail"], "· cost:", run["cost_usd"])
    return run


def check_all(oc, sources=False):
    """The brand check on every edit, or (sources) on the reference images the edits started from."""
    rules = GUIDE.read_text(encoding="utf-8")
    checks = []
    items = [{"name": r, "path": MEDIA / "reference" / f"{r}.jpg"} for r in sorted({e["image"] for e in EDITS})] \
        if sources else [{"name": e["name"], "path": OUT / f"{e['name']}.jpg"} for e in EDITS]
    for e in items:
        url = "data:image/jpeg;base64," + base64.b64encode(e["path"].read_bytes()).decode()
        r = oc.responses.create(
            model=CHAT_DEPLOYMENT, reasoning={"effort": "none"},
            instructions="You check images for Nexa Air's brand team against its brand and visual policy guide:\n" + rules,
            input=[{"role": "user", "content": [
                {"type": "input_text", "text": "Check this image against the guide's rules for images."},
                {"type": "input_image", "image_url": url, "detail": "high"}]}],
            text={"format": {"type": "json_schema", "name": "brand_check", "strict": True, "schema": BRAND_SCHEMA}})
        c = json.loads(r.output_text)
        # the verdict is computed here from the fields, never asked of the model (Lesson 7.1)
        c["on_brand"] = c["nexa_air_tail"] and not (c["other_airline_marks"] or c["text_in_image"]
                                                    or c["recognizable_people"] or c["watermark"])
        checks.append({"name": e["name"], **c, "input_tokens": r.usage.input_tokens,
                       "output_tokens": r.usage.output_tokens})
        print(e["name"], "on brand" if c["on_brand"] else "OFF BRAND", "·", c["reason"])
    return {"deployment": CHAT_DEPLOYMENT, "checks": checks}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["edit", "measure", "check", "sources", "low"])
    ap.add_argument("--save")
    ap.add_argument("--edits", default="edits.json", help="low: the saved edit run, for the medium edit's cost")
    a = ap.parse_args()
    if a.task == "measure":
        run = measure()
    elif a.task == "sources":
        run = check_all(client(), sources=True)
    elif a.task == "low":
        run = red_tail_low(client(), a.edits)
    else:
        run = {"edit": edit_all, "check": check_all}[a.task](client())
    if a.save:
        Path(a.save).write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
