"""Lesson 7.4: describe Nexa Air's pictures with a multimodal model in Microsoft Foundry.

Short and detailed captions for one picture, captions for ten pictures in one request, alt text and longer
descriptions that the code checks, and answers grounded in what a picture shows.

Run it from the root of your fork, after `python generate_data.py` (its last step downloads the pictures), with your
lab set up as in Lab 4.1. Lab 7.4 in Resources/ goes through it step by step:

    python notebooks/lesson_7_4_describe_images.py captions --save captions.json   # 10 scenes, short and detailed
    python notebooks/lesson_7_4_describe_images.py batch --save batch.json         # 10 bag photos, one by one and together
    python notebooks/lesson_7_4_describe_images.py alt --save alt_text.json        # 40 scenes, alt text + description
    python notebooks/lesson_7_4_describe_images.py ask --save vqa.json             # 10 scenes, every question in QUESTIONS

Every call goes to gpt-5.4-mini with reasoning effort none and a strict JSON schema. Each run costs one to three cents.
KINDS says what the first ten scenes show: one picture of each kind.

You sign in with `az login`, no key in the code.
"""
import argparse
import base64
import json
import os
import re
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

DEPLOYMENT = "gpt-5.4-mini"
MEDIA = Path("Datasets/media/images")
SCENES = [f"SCN-{i:03d}" for i in range(1, 41)]
BAGS = [f"BAG-{i:03d}" for i in range(1, 11)]
KINDS = {"SCN-001": "gate at dawn", "SCN-002": "check-in hall", "SCN-003": "baggage hall", "SCN-004": "taxiing in snow",
         "SCN-005": "gate seating", "SCN-006": "ramp with a belt loader", "SCN-007": "de-icing",
         "SCN-008": "cabin aisle", "SCN-009": "curb at night", "SCN-010": "departures board area"}
ALT_MAX = 125               # our rule for the Nexa Air app (characters)
BANNED_START = re.compile(r"^(an? )?(image|picture|photo|photograph) of\b", re.I)

CAPTION = {"type": "object", "additionalProperties": False, "required": ["caption"],
           "properties": {"caption": {"type": "string"}}}
MANY = {"type": "object", "additionalProperties": False, "required": ["captions"],
        "properties": {"captions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["image_id", "caption"],
            "properties": {"image_id": {"type": "string"}, "caption": {"type": "string"}}}}}}
ALT = {"type": "object", "additionalProperties": False, "required": ["alt_text", "extended_description"],
       "properties": {"alt_text": {"type": "string"}, "extended_description": {"type": "string"}}}
ANSWERS = {"type": "object", "additionalProperties": False, "required": ["answers"],
           "properties": {"answers": {"type": "array", "items": {
               "type": "object", "additionalProperties": False, "required": ["question", "answer", "evidence"],
               "properties": {"question": {"type": "string"},
                              "answer": {"type": "string", "enum": ["yes", "no", "not visible"]},
                              "evidence": {"type": "string",
                                           "description": "what in the picture shows it, or why it can't be seen"}}}}}}

CONCISE = "Write a caption of at most 12 words for this photo for Nexa Air's media library."
DETAILED = ("Write a detailed caption of 40 to 60 words for this photo for Nexa Air's media library: the setting, "
            "the main objects, the light and the weather. Describe only what you can see.")
ALT_RULES = (f"Write alt text and an extended description for this photo on Nexa Air's website. Alt text: at most "
             f"{ALT_MAX} characters, the photo's purpose and main content, no 'image of' or 'photo of', nothing you "
             "can't see. Extended description: two to four sentences for readers who want more detail: the setting, "
             "the objects and their positions, the light and the weather.")
QUESTIONS = ["Is an aircraft being sprayed by a de-icing truck?",
             "Was this picture taken inside an aircraft cabin?",
             "What flight number is shown on the aircraft or on a sign?"]
GROUNDED = ("Answer each question about the photo from what you can see in it. Answer yes or no only when the photo "
            "shows it; answer 'not visible' when the photo can't tell you. For each answer, give the visual evidence.")


def client():
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    return project.get_openai_client()


def image_part(path, detail):
    url = "data:image/jpeg;base64," + base64.b64encode(Path(path).read_bytes()).decode()
    return {"type": "input_image", "image_url": url, "detail": detail}


def ask(oc, content, schema, name):
    r = oc.responses.create(model=DEPLOYMENT, reasoning={"effort": "none"},
                            input=[{"role": "user", "content": content}],
                            text={"format": {"type": "json_schema", "name": name, "strict": True, "schema": schema}})
    return json.loads(r.output_text), {"input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens}


def captions(oc):
    rows = []
    for sid in SCENES[:10]:
        p = MEDIA / "scenes" / f"{sid}.jpg"
        short, u1 = ask(oc, [{"type": "input_text", "text": CONCISE}, image_part(p, "low")], CAPTION, "caption")
        long, u2 = ask(oc, [{"type": "input_text", "text": DETAILED}, image_part(p, "high")], CAPTION, "caption")
        rows.append({"image": sid, "kind": KINDS[sid], "concise": short["caption"], "concise_detail": "low",
                     "concise_usage": u1, "detailed": long["caption"], "detailed_detail": "high", "detailed_usage": u2})
        print(sid, "|", short["caption"], "|", len(long["caption"].split()), "words")
    return {"deployment": DEPLOYMENT, "captions": rows}


def batch(oc):
    single = []
    for bid in BAGS:
        out, u = ask(oc, [{"type": "input_text", "text": CONCISE}, image_part(MEDIA / "bags" / f"{bid}.jpg", "low")],
                     CAPTION, "caption")
        single.append({"image_id": bid, "caption": out["caption"], **u})
    content = [{"type": "input_text", "text": "Caption each photo for Nexa Air's media library, at most 12 words "
                                              "each. Return one caption per image, with the image ID given before it."}]
    for bid in BAGS:
        content += [{"type": "input_text", "text": f"Image ID: {bid}"}, image_part(MEDIA / "bags" / f"{bid}.jpg", "low")]
    many, u = ask(oc, content, MANY, "captions")
    print("single:", sum(s["input_tokens"] for s in single), "input tokens in", len(single), "calls; batch:",
          u["input_tokens"], "in 1 call;", len(many["captions"]), "captions")
    return {"deployment": DEPLOYMENT, "single": single, "batch": {**many, **u}}


def alt(oc):
    rows = []
    for sid in SCENES:
        out, u = ask(oc, [{"type": "input_text", "text": ALT_RULES}, image_part(MEDIA / "scenes" / f"{sid}.jpg", "low")],
                     ALT, "alt_text")
        a = out["alt_text"]
        rows.append({"image": sid, **out, **u, "alt_chars": len(a), "within_limit": len(a) <= ALT_MAX,
                     "banned_start": bool(BANNED_START.match(a)),
                     "extended_sentences": len(re.findall(r"[.!?](\s|$)", out["extended_description"]))})
    ok = sum(r["within_limit"] and not r["banned_start"] for r in rows)
    print(f"{ok} of {len(rows)} alt texts pass both rules")
    return {"deployment": DEPLOYMENT, "alt_max": ALT_MAX, "alt": rows}


def truth(sid, question):
    if question == QUESTIONS[0]:
        return "yes" if KINDS[sid] == "de-icing" else "no"
    if question == QUESTIONS[1]:
        return "yes" if KINDS[sid] == "cabin aisle" else "no"
    return "not visible"        # the media pack's pictures carry no readable text


def ask_all(oc):
    rows = []
    for sid in SCENES[:10]:
        text = GROUNDED + "\n" + "\n".join(f"{i + 1}. {q}" for i, q in enumerate(QUESTIONS))
        out, u = ask(oc, [{"type": "input_text", "text": text}, image_part(MEDIA / "scenes" / f"{sid}.jpg", "high")],
                     ANSWERS, "answers")
        for q, a in zip(QUESTIONS, out["answers"]):
            rows.append({"image": sid, "kind": KINDS[sid], "question": q, "answer": a["answer"],
                         "evidence": a["evidence"], "truth": truth(sid, q), "right": a["answer"] == truth(sid, q)})
        rows[-1]["usage"] = u
    print(sum(r["right"] for r in rows), "of", len(rows), "answers match the picture")
    return {"deployment": DEPLOYMENT, "questions": QUESTIONS, "answers": rows}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["captions", "batch", "alt", "ask"])
    ap.add_argument("--save")
    a = ap.parse_args()
    run = {"captions": captions, "batch": batch, "alt": alt, "ask": ask_all}[a.task](client())
    if a.save:
        Path(a.save).write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
