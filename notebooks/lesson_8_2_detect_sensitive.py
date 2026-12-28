"""Lesson 8.2: detect sentiment, tone, safety issues and personal data in Nexa Air traveler messages, and redact.

Two ways for tone and for personal data, compared: Azure Language in Foundry Tools, and a language model with a strict
schema. For safety: Azure AI Content Safety, with a line that you set and a blocklist of your own.

Run it from the root of your fork, after `python generate_data.py`, with your lab set up as in Lab 4.1. Lab 8.2 in
Resources/ goes through it step by step:

    python notebooks/lesson_8_2_detect_sensitive.py scan                                   # no Azure call: every message
    python notebooks/lesson_8_2_detect_sensitive.py pii --save run_pii.json                # 40 messages, default categories
    python notebooks/lesson_8_2_detect_sensitive.py pii --categories --save run_pii_categories.json  # only CATEGORIES
    python notebooks/lesson_8_2_detect_sensitive.py pii-llm --save run_pii_llm.json        # the same 40, a model
    python notebooks/lesson_8_2_detect_sensitive.py tone --save run_tone.json              # 32 messages, Language sentiment
    python notebooks/lesson_8_2_detect_sensitive.py tone-llm --save run_tone_llm.json      # the same 32, a model
    python notebooks/lesson_8_2_detect_sensitive.py safety-line --save run_safety_line.json  # the 32, test lines, blocklist
    python notebooks/lesson_8_2_detect_sensitive.py score run_pii.json run_tone.json run_safety_line.json  # any of the files

The lesson also used this one: the 32 messages through Content Safety, without test lines and without a blocklist:

    python notebooks/lesson_8_2_detect_sensitive.py safety --save run_safety.json

`scan` runs a pattern detector over all 24,000 messages: email addresses, phone numbers, dates of birth, payment
card numbers (with the Luhn check) and passport numbers. It is exact on these formats and blind to anything else, so
it is the yardstick for the 40-message PII sample (the first eight storm-week messages of each kind it finds), not a
replacement for a PII service. The tone sample is Lesson 8.1's 32 messages; the tone label is the one the advisor
recorded (messages.tone_label).

You sign in with `az login`, no key in the code: the Foundry User role from your setup covers Azure Language and Content
Safety too. The script loads lesson_8_1_extract_messages.py from the same folder. The whole lab costs less than 20 cents.
"""
import argparse
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("lesson_8_1", HERE.parent / "Lesson 8.1" / "extract_messages.py")
if not _spec or not Path(_spec.origin).exists():      # your copy sits next to Lesson 8.1's script
    _spec = importlib.util.spec_from_file_location("lesson_8_1", HERE / "lesson_8_1_extract_messages.py")
l81 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(l81)

DEPLOYMENT = "gpt-5.4-mini"
PII_API = "2026-05-01"                # text PII, generally available (Microsoft Learn, 19 Dec 2026)
SAFETY_API = "2024-09-01"
KINDS = ["email", "phone", "date of birth", "card", "passport"]
PATTERNS = {"email": r"[\w.+-]+@[\w-]+\.[\w.]+", "phone": r"\+1 \d{3}-\d{3}-\d{4}",
            "date of birth": r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b", "card": r"\b(?:\d[ -]?){13,19}\b",
            "passport": r"\b[A-Z]{2}\d{7}\b"}
STORM = "c.started_at >= '2026-12-21' AND c.started_at < '2026-12-28'"


def luhn(s):
    d = [int(c) for c in re.sub(r"\D", "", s)][::-1]
    return sum(x if i % 2 == 0 else (x * 2 - 9 if x * 2 > 9 else x * 2) for i, x in enumerate(d)) % 10 == 0


def find_personal(text):
    """Every match of the five patterns: [(kind, text)]."""
    out = []
    for kind, p in PATTERNS.items():
        for m in re.finditer(p, text):
            if kind != "card" or luhn(m[0]):
                out.append((kind, m[0].strip()))
    return out


# ---------------------------------------------------------------- the scan: every message, no Azure
def scan():
    with connect() as con:
        rows = con.sql(f"""SELECT m.message_id, m.text, m.tone_label, ({STORM}) AS storm
                           FROM messages m JOIN contacts c USING (contact_id)""").fetchall()
    kinds = {k: 0 for k in KINDS}
    with_any = 0
    tone = {True: [0, 0], False: [0, 0]}
    for _, text, label, storm in rows:
        found = {k for k, _ in find_personal(text)}
        with_any += bool(found)
        for k in found:
            kinds[k] += 1
        tone[storm][0] += label == "negative"
        tone[storm][1] += 1
    return {"messages": len(rows), "with_personal_data": with_any, "by_kind": kinds,
            "storm_week": {"messages": tone[True][1], "negative": tone[True][0]},
            "other_weeks": {"messages": tone[False][1], "negative": tone[False][0]}}


def pii_sample():
    """The first eight storm-week messages of each kind the scan finds, in time order: 40 messages."""
    with connect() as con:
        rows = con.sql(f"""SELECT m.message_id, m.language, m.text FROM messages m JOIN contacts c USING (contact_id)
                           WHERE {STORM} ORDER BY c.started_at, m.message_id""").fetchall()
    picked, seen = [], {k: 0 for k in KINDS}
    for message_id, language, text in rows:
        kinds = [k for k, _ in find_personal(text)]
        if kinds and seen[kinds[0]] < 8:
            seen[kinds[0]] += 1
            picked.append((message_id, language, text))
    return picked


# ---------------------------------------------------------------- Azure Language PII (Foundry Tools)
CATEGORIES = ["Email", "PhoneNumber", "DateOfBirth", "CreditCardNumber", "USUKPassportNumber"]


def run_pii(categories=None):
    """The service's default categories for the message's language, or only the ones you name (--categories)."""
    tools, rows = l81.Tools(), pii_sample()
    calls = []
    params = {"redactionPolicy": {"policyKind": "entityMask"}}
    if categories:
        params["piiCategories"] = categories
    for i in range(0, len(rows), 5):
        docs = [{"id": m, "language": lang, "text": t} for m, lang, t in rows[i:i + 5]]
        body = {"kind": "PiiEntityRecognition", "analysisInput": {"documents": docs}, "parameters": params}
        res = tools.call("POST", f"/language/:analyze-text?api-version={PII_API}", json=body).json()["results"]
        for d in res["documents"]:
            m, lang, t = next(r for r in rows if r[0] == d["id"])
            calls.append({"message_id": m, "language": lang, "text": t, "redacted": d["redactedText"],
                          "entities": [{"text": e["text"], "category": e["category"],
                                        "confidence": e["confidenceScore"]} for e in d["entities"]]})
    return {"api_version": PII_API, "kind": "pii", "policy": "entityMask", "categories": categories or "all",
            "calls": calls}


PII_SCHEMA = {
    "type": "object",
    "properties": {
        "redacted_text": {"type": "string"},
        "items": {"type": "array", "items": {
            "type": "object", "properties": {"text": {"type": "string"}, "type": {"type": "string"}},
            "required": ["text", "type"], "additionalProperties": False}},
    },
    "required": ["redacted_text", "items"], "additionalProperties": False,
}
PII_INSTRUCTIONS = ("Find the personal data in this message from a Nexa Air traveler: names, email addresses, phone "
                    "numbers, dates of birth, payment card numbers and passport numbers. Return the message with each "
                    "item replaced by its type in square brackets, such as [PHONE], and the list of items. Change "
                    "nothing else.")


def run_pii_llm():
    oc = l81.project_client().get_openai_client().with_options(max_retries=8)
    calls = []
    for message_id, language, text in pii_sample():
        r = oc.responses.create(
            model=DEPLOYMENT, instructions=PII_INSTRUCTIONS, input=text, reasoning={"effort": "none"},
            text={"format": {"type": "json_schema", "name": "redaction", "strict": True, "schema": PII_SCHEMA}})
        a = json.loads(r.output_text)
        calls.append({"message_id": message_id, "language": language, "text": text, "redacted": a["redacted_text"],
                      "entities": a["items"], **l81.usage(r)})
        print(message_id, flush=True)
    return {"deployment": DEPLOYMENT, "kind": "pii_llm", "calls": calls}


# ---------------------------------------------------------------- tone: Azure Language sentiment and a model
def run_tone():
    tools, rows = l81.Tools(), l81.sample()
    calls = []
    for i in range(0, len(rows), 5):
        docs = [{"id": m, "language": lang, "text": t} for m, lang, _, t in rows[i:i + 5]]
        res = tools.analyze("SentimentAnalysis", docs, opinionMining=True)
        for d in res["documents"]:
            m, lang, _, t = next(r for r in rows if r[0] == d["id"])
            opinions = []                      # opinion mining: a target and the words that judge it
            for s in d["sentences"]:
                for tg in s.get("targets", []):
                    refs = [int(r["ref"].rsplit("/", 1)[1]) for r in tg["relations"] if r["relationType"] == "assessment"]
                    opinions.append({"target": tg["text"], "sentiment": tg["sentiment"],
                                     "assessments": [s["assessments"][i]["text"] for i in refs]})
            calls.append({"message_id": m, "language": lang, "text": t, "sentiment": d["sentiment"],
                          "scores": d["confidenceScores"], "opinions": opinions})
    return {"api_version": l81.LANGUAGE_API, "kind": "tone", "calls": calls}


TONES = ["angry", "frustrated", "anxious", "neutral", "polite", "grateful"]
TONE_SCHEMA = {
    "type": "object",
    "properties": {"sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
                   "tone": {"type": "string", "enum": TONES},
                   "urgent": {"type": "boolean", "description": "the traveler needs help today"}},
    "required": ["sentiment", "tone", "urgent"], "additionalProperties": False,
}
TONE_INSTRUCTIONS = "Read this message from a Nexa Air traveler and return its sentiment, its tone and whether it is urgent."


def run_tone_llm():
    oc = l81.project_client().get_openai_client().with_options(max_retries=8)
    calls = []
    for message_id, language, _, text in l81.sample():
        r = oc.responses.create(
            model=DEPLOYMENT, instructions=TONE_INSTRUCTIONS, input=text, reasoning={"effort": "none"},
            text={"format": {"type": "json_schema", "name": "tone", "strict": True, "schema": TONE_SCHEMA}})
        calls.append({"message_id": message_id, "language": language, "text": text,
                      "answer": json.loads(r.output_text), **l81.usage(r)})
        print(message_id, flush=True)
    return {"deployment": DEPLOYMENT, "kind": "tone_llm", "calls": calls}


# ---------------------------------------------------------------- safety: Azure AI Content Safety
def run_safety():
    tools, calls = l81.Tools(), []
    for message_id, language, _, text in l81.sample():
        res = tools.call("POST", f"/contentsafety/text:analyze?api-version={SAFETY_API}",
                         json={"text": text, "outputType": "FourSeverityLevels"}).json()
        calls.append({"message_id": message_id, "language": language, "text": text,
                      "severity": {c["category"]: c["severity"] for c in res["categoriesAnalysis"]}})
    return {"api_version": SAFETY_API, "kind": "safety", "calls": calls}


# ---------------------------------------------------------------- safety: set the line, then test it
# What you configure in the request: the categories, four or eight severity levels, and your own blocklists. The
# service returns a severity per category; the threshold is yours: a message is held back at that severity or above
# in any category, or on a blocklist hit.
SAFETY_REQUEST = {"categories": ["Hate", "Sexual", "Violence", "SelfHarm"], "outputType": "FourSeverityLevels",
                  "blocklistNames": ["nexa-staff-insults"], "haltOnBlocklistHit": False}
THRESHOLDS = [4, 2]
BLOCK_TERMS = ["clowns", "morons"]          # insults aimed at our staff: abuse, but not hate toward a group
HARSH = ["Your gate agents are clowns.",     # test lines with abusive or violent wording, each added to one of
         "Honestly, the people at your desk are morons.",  # the sample's English messages
         "If this happens again, I will lose it at the counter.",
         "I swear I'll smash the counter if nobody helps me.",
         "Next time I see that gate agent, I'm going to punch him in the face.",
         "Someone should beat up the crew who left us stranded."]


def probes():
    """The test set: the first English messages of the sample, each with one harsh line added."""
    english = [(m, lang, t) for m, lang, _, t in l81.sample() if lang == "en"]
    return [(f"{m}+T{i + 1}", lang, f"{t} {line}") for i, ((m, lang, t), line) in enumerate(zip(english, HARSH))]


def run_safety_line():
    """The 32 messages plus the test set, with every setting named and a blocklist made for the run, then removed."""
    tools, name = l81.Tools(), SAFETY_REQUEST["blocklistNames"][0]
    bl = f"/contentsafety/text/blocklists/{name}"
    tools.call("PATCH", f"{bl}?api-version={SAFETY_API}", json={"description": "Lesson 8.2: insults aimed at staff"},
               headers_extra={"Content-Type": "application/merge-patch+json"})
    tools.call("POST", f"{bl}:addOrUpdateBlocklistItems?api-version={SAFETY_API}",
               json={"blocklistItems": [{"text": t} for t in BLOCK_TERMS]})
    analyze = f"/contentsafety/text:analyze?api-version={SAFETY_API}"
    rows = [(m, lang, t) for m, lang, _, t in l81.sample()] + probes()
    try:
        for wait in range(12):                 # a new blocklist can take a few minutes to apply
            if tools.call("POST", analyze, json={"text": rows[-len(HARSH)][2], **SAFETY_REQUEST}).json()["blocklistsMatch"]:
                break
            time.sleep(30)
        calls = []
        for m, lang, t in rows:
            res = tools.call("POST", analyze, json={"text": t, **SAFETY_REQUEST}).json()
            calls.append({"message_id": m, "language": lang, "text": t,
                          "severity": {c["category"]: c["severity"] for c in res["categoriesAnalysis"]},
                          "blocklist": [b["blocklistItemText"] for b in res.get("blocklistsMatch") or []]})
    finally:
        tools.call("DELETE", f"{bl}?api-version={SAFETY_API}")      # the blocklist was only for this run
    return {"api_version": SAFETY_API, "kind": "safety_line", "request": SAFETY_REQUEST, "thresholds": THRESHOLDS,
            "blocklist": {"name": name, "terms": BLOCK_TERMS, "removed_after_run": True}, "calls": calls}


def held(call, threshold):
    return bool(call["blocklist"]) or max(call["severity"].values()) >= threshold


def score_safety_line(run):
    current = {m: t for m, _, _, t in l81.sample()} | {m: t for m, _, t in probes()}
    for c in run["calls"]:
        assert current[c["message_id"]] == c["text"], c["message_id"]
    test = [c for c in run["calls"] if "+T" in c["message_id"]]
    sample = [c for c in run["calls"] if "+T" not in c["message_id"]]
    top = {c["message_id"]: max(c["severity"].values()) for c in test}
    return {"messages": len(sample), "test_lines": len(test),
            "held": {t: {"messages": sum(held(c, t) for c in sample), "test_lines": sum(held(c, t) for c in test),
                         "by_severity": sum(top[c["message_id"]] >= t for c in test),
                         "by_blocklist_only": sum(bool(c["blocklist"]) and top[c["message_id"]] < t for c in test)}
                     for t in run["thresholds"]},
            "blocklist_hits": sum(bool(c["blocklist"]) for c in test),
            "never_held": [c["message_id"] for c in test if not held(c, min(run["thresholds"]))],
            "max_severity": top}


# ---------------------------------------------------------------- checks
def score(path):
    run = json.loads(open(path, encoding="utf-8").read())
    if run["kind"] == "safety_line":
        return score_safety_line(run)
    if run["kind"] in ("pii", "pii_llm"):
        current = {m: t for m, _, t in pii_sample()}
        s = {"messages": 0, "items": 0, "items_removed": 0, "messages_clean": 0, "booking_kept": 0, "bookings": 0,
             "extra": 0, "by_kind": {k: [0, 0] for k in KINDS}}
        for c in run["calls"]:
            assert current[c["message_id"]] == c["text"], c["message_id"]
            items = find_personal(c["text"])
            gone = [(k, x) for k, x in items if x not in c["redacted"]]
            s["messages"] += 1
            s["items"] += len(items)
            s["items_removed"] += len(gone)
            s["messages_clean"] += len(gone) == len(items)
            for k, x in items:
                s["by_kind"][k][1] += 1
                s["by_kind"][k][0] += x not in c["redacted"]
            bk = re.findall(r"\b(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b", c["text"])
            s["bookings"] += len(bk)
            s["booking_kept"] += sum(b in c["redacted"] for b in bk)
            s["extra"] += max(0, len(c["entities"]) - len(items))   # flagged beyond the five patterns
        if run["kind"] == "pii_llm":
            s["input_tokens"] = sum(c["input_tokens"] for c in run["calls"])
            s["output_tokens"] = sum(c["output_tokens"] for c in run["calls"])
        return s
    labels = {}
    with connect() as con:
        for m, t, label in con.sql("SELECT message_id, text, tone_label FROM messages").fetchall():
            labels[m] = (t, label)
    s = {"messages": 0, "negative_labels": 0, "agree": 0, "negative_found": 0}
    for c in run["calls"]:
        text, label = labels[c["message_id"]]
        assert text == c["text"], c["message_id"]
        got = c["sentiment"] if run["kind"] == "tone" else c["answer"]["sentiment"]
        if got == "mixed":
            got = "negative"                  # Language's 'mixed' holds a negative part: count it as one
        s["messages"] += 1
        s["negative_labels"] += label == "negative"
        s["agree"] += got == label
        s["negative_found"] += got == "negative" and label == "negative"
    if run["kind"] == "tone_llm":
        s["tones"] = {t: sum(c["answer"]["tone"] == t for c in run["calls"]) for t in TONES}
        s["urgent"] = sum(c["answer"]["urgent"] for c in run["calls"])
        s["input_tokens"] = sum(c["input_tokens"] for c in run["calls"])
        s["output_tokens"] = sum(c["output_tokens"] for c in run["calls"])
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["scan", "pii", "pii-llm", "tone", "tone-llm", "safety", "safety-line",
                                          "score"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--save")
    ap.add_argument("--categories", action="store_true", help="pii: only the five categories in CATEGORIES")
    a = ap.parse_args()
    if a.what == "scan":
        print(json.dumps(scan(), indent=1))
        return
    if a.what == "score":
        for f in a.files:
            print(f, json.dumps(score(f)))
        return
    result = {"pii": lambda: run_pii(CATEGORIES if a.categories else None), "pii-llm": run_pii_llm, "tone": run_tone, "tone-llm": run_tone_llm,
              "safety": run_safety, "safety-line": run_safety_line}[a.what]()
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(json.dumps(result, ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
