"""Lesson 8.1: extract entities, topics and summaries from Nexa Air traveler messages as JSON, two ways.

Generative prompting with a strict JSON schema (gpt-5.4-mini in your Foundry project), and Azure Language in Foundry
Tools (prebuilt entity recognition, key phrases and summarization), then a comparison of what each returns.

Run it from the root of your fork, after `python generate_data.py`, with your lab set up as in Lab 4.1. Lab 8.1 in
Resources/ goes through it step by step:

    python notebooks/lesson_8_1_extract_messages.py mix                                # no Azure call: the topic mix
    python notebooks/lesson_8_1_extract_messages.py llm --save run_llm.json            # 32 messages, strict JSON schema
    python notebooks/lesson_8_1_extract_messages.py language --save run_language.json  # the same 32, Azure Language
    python notebooks/lesson_8_1_extract_messages.py score run_llm.json run_language.json
    python notebooks/lesson_8_1_extract_messages.py digest --save run_digest.json      # one day, summarized both ways

The sample: the first eight storm-week messages (21 to 27 December 2026) in each of English, Spanish, French and
German, 32 in all. The checks are a script's, not a model's: the topic against the contact reason the advisor
recorded, the flight number and the booking reference against what is written in the message (a regular
expression), and the cities against Nexa Air's airport list.

Azure Language runs on the same Foundry resource as your models, keyless: the Foundry User role from your setup covers
it. The Language endpoint is your resource's https://<your-resource>.cognitiveservices.azure.com; the script derives it
from FOUNDRY_PROJECT_ENDPOINT, or set FOUNDRY_TOOLS_ENDPOINT. The whole lab costs less than 20 cents.

Keep this file and its name: the scripts of Lessons 8.2 to 8.6 load it.
"""
import argparse
import json
import os
import re
import sys
import time

import certifi
import requests

os.environ.setdefault("SSL_CERT_FILE", certifi.where())   # before any Azure import: WebSocket clients check TLS with it
from azure.ai.projects import AIProjectClient  # noqa: E402
from azure.identity import DefaultAzureCredential  # noqa: E402

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

DEPLOYMENT = "gpt-5.4-mini"
LANGUAGE_API = "2024-11-01"
TOPICS = ["rebooking and changes", "refunds and credits", "baggage", "booking help and seats", "loyalty and account",
          "flight status and disruption information", "special assistance", "compensation claims", "other"]
ENTITY_TYPES = ["flight_number", "booking_reference", "city_or_airport", "date_or_time", "person_name",
                "contact_detail", "money_amount", "other"]
SAMPLE = """
SELECT m.message_id, m.language, c.topic, m.text
FROM messages m JOIN contacts c USING (contact_id)
WHERE c.started_at >= '2026-12-21' AND c.started_at < '2026-12-28'
QUALIFY ROW_NUMBER() OVER (PARTITION BY m.language ORDER BY c.started_at, m.message_id) <= 8
ORDER BY CASE m.language WHEN 'en' THEN 1 WHEN 'es' THEN 2 WHEN 'fr' THEN 3 ELSE 4 END, c.started_at"""
DAY = """
SELECT m.message_id, c.topic, m.text
FROM messages m JOIN contacts c USING (contact_id)
WHERE c.started_at >= '2026-12-22' AND c.started_at < '2026-12-23' AND m.language = 'en'
ORDER BY c.started_at, m.message_id"""
MIX = """
SELECT c.topic, count(*) AS messages
FROM messages m JOIN contacts c USING (contact_id)
GROUP BY c.topic ORDER BY messages DESC"""

SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "enum": TOPICS},
        "entities": {"type": "array", "items": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": "the words exactly as written in the message"},
                           "type": {"type": "string", "enum": ENTITY_TYPES}},
            "required": ["text", "type"], "additionalProperties": False}},
        "summary": {"type": "string", "description": "one sentence in English, at most 20 words"},
    },
    "required": ["topic", "entities", "summary"],
    "additionalProperties": False,
}
INSTRUCTIONS = (
    "You turn one message from a Nexa Air traveler into JSON for the customer service team.\n"
    "topic: the one topic that best fits what the traveler wants.\n"
    "entities: every flight number, booking reference, city or airport, date or time, person's name, contact detail "
    "and money amount, each copied exactly as written in the message; a flight number is the digits after "
    "'Nexa Air'.\n"
    "summary: one sentence in English, at most 20 words, saying what the traveler needs.")

DIGEST_SCHEMA = {
    "type": "object",
    "properties": {
        "themes": {"type": "array", "items": {
            "type": "object",
            "properties": {"topic": {"type": "string", "enum": TOPICS},
                           "message_count": {"type": "integer"},
                           "what_travelers_say": {"type": "string"},
                           "example_message_id": {"type": "string"}},
            "required": ["topic", "message_count", "what_travelers_say", "example_message_id"],
            "additionalProperties": False}},
        "overall": {"type": "string"},
    },
    "required": ["themes", "overall"],
    "additionalProperties": False,
}
DIGEST_INSTRUCTIONS = (
    "You read one day of messages from Nexa Air travelers, one per line as 'MESSAGE_ID: text'. Return the three "
    "biggest themes by topic, how many messages each holds, what travelers say in at most 25 words, and one example "
    "message ID; then one sentence on the day overall.")


# ---------------------------------------------------------------- clients (keyless, Lesson 4.1)
def project_client():
    return AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())


def tools_endpoint():
    """https://<resource>.cognitiveservices.azure.com, the Foundry Tools endpoint of the same resource."""
    if os.environ.get("FOUNDRY_TOOLS_ENDPOINT"):
        return os.environ["FOUNDRY_TOOLS_ENDPOINT"].rstrip("/")
    host = re.match(r"https://([^.]+)\.services\.ai\.azure\.com", os.environ["FOUNDRY_PROJECT_ENDPOINT"])
    return f"https://{host[1]}.cognitiveservices.azure.com"


class Tools:
    """Foundry Tools REST calls with a Microsoft Entra token; waits and retries on 429 and 5xx."""

    def __init__(self):
        self.base, self.cred, self.token = tools_endpoint(), DefaultAzureCredential(), None

    def headers(self):
        if not self.token or self.token.expires_on - time.time() < 300:
            self.token = self.cred.get_token("https://cognitiveservices.azure.com/.default")
        return {"Authorization": f"Bearer {self.token.token}"}

    def call(self, method, url, headers_extra=None, **kw):
        for attempt in range(8):
            r = requests.request(method, url if url.startswith("http") else self.base + url,
                                 headers={**self.headers(), **(headers_extra or {})}, timeout=120, **kw)
            if r.status_code not in (429, 500, 502, 503):
                r.raise_for_status()
                return r
            time.sleep(float(r.headers.get("Retry-After", 2 ** attempt)))
        r.raise_for_status()

    def analyze(self, kind, docs, **parameters):
        """Azure Language analyze-text, synchronous kinds (EntityRecognition, KeyPhraseExtraction, ...)."""
        body = {"kind": kind, "analysisInput": {"documents": docs}, "parameters": parameters}
        return self.call("POST", f"/language/:analyze-text?api-version={LANGUAGE_API}", json=body).json()["results"]

    def job(self, docs, tasks):
        """Azure Language analyze-text jobs (summarization): submit, then poll until done."""
        r = self.call("POST", f"/language/analyze-text/jobs?api-version={LANGUAGE_API}",
                      json={"analysisInput": {"documents": docs}, "tasks": tasks})
        loc = r.headers["operation-location"]
        while True:
            j = self.call("GET", loc).json()
            if j["status"] in ("succeeded", "failed", "partiallyCompleted"):
                return j
            time.sleep(2)


def usage(r):
    u = r.usage
    return {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
            "reasoning_tokens": u.output_tokens_details.reasoning_tokens}


# ---------------------------------------------------------------- the truth a script can check
def cities():
    with connect() as con:
        return sorted({c for (c,) in con.sql("SELECT DISTINCT city FROM airports").fetchall()}, key=len, reverse=True)


def truth(text, city_list):
    f = re.findall(r"Nexa Air (\d+)", text)
    b = re.findall(r"\b(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b", text)  # booking references: six capitals or digits
    found, rest = [], text
    for c in city_list:                       # longest names first, so "Kansas City" wins over a shorter match
        if re.search(rf"\b{re.escape(c)}\b", rest):
            found.append(c)
            rest = re.sub(rf"\b{re.escape(c)}\b", " ", rest)
    return {"flight_numbers": sorted(set(f)), "booking_references": sorted(set(b)), "cities": sorted(found)}


def sample():
    with connect() as con:
        return con.sql(SAMPLE).fetchall()


# ---------------------------------------------------------------- generative prompting with a strict schema
def run_llm():
    oc = project_client().get_openai_client().with_options(max_retries=8)
    calls = []
    for message_id, language, topic, text in sample():
        r = oc.responses.create(
            model=DEPLOYMENT, instructions=INSTRUCTIONS, input=text, reasoning={"effort": "none"},
            text={"format": {"type": "json_schema", "name": "traveler_message", "strict": True, "schema": SCHEMA}})
        calls.append({"message_id": message_id, "language": language, "text": text,
                      "answer": json.loads(r.output_text), **usage(r)})
        print(message_id, calls[-1]["answer"]["topic"], flush=True)
    return {"deployment": DEPLOYMENT, "kind": "llm", "calls": calls}


# ---------------------------------------------------------------- Azure Language (Foundry Tools)
def run_language():
    tools, rows = Tools(), sample()
    docs = [{"id": m, "language": lang, "text": t} for m, lang, _, t in rows]
    ner, phrases = {}, {}
    for i in range(0, len(docs), 5):          # up to 5 documents per synchronous request
        for d in tools.analyze("EntityRecognition", docs[i:i + 5])["documents"]:
            ner[d["id"]] = [{"text": e["text"], "category": e["category"], "subcategory": e.get("subcategory"),
                             "confidence": e["confidenceScore"]} for e in d["entities"]]
        for d in tools.analyze("KeyPhraseExtraction", docs[i:i + 5])["documents"]:
            phrases[d["id"]] = d["keyPhrases"]
    calls = [{"message_id": m, "language": lang, "text": t, "entities": ner[m], "key_phrases": phrases[m]}
             for m, lang, _, t in rows]
    return {"api_version": LANGUAGE_API, "kind": "language", "text_records": 2 * len(docs), "calls": calls}


# ---------------------------------------------------------------- one day, summarized both ways
def run_digest():
    with connect() as con:
        rows = con.sql(DAY).fetchall()
    doc = "\n".join(f"{m}: {t}" for m, _, t in rows)
    oc = project_client().get_openai_client().with_options(max_retries=8)
    r = oc.responses.create(
        model=DEPLOYMENT, instructions=DIGEST_INSTRUCTIONS, input=doc, reasoning={"effort": "none"},
        text={"format": {"type": "json_schema", "name": "day_digest", "strict": True, "schema": DIGEST_SCHEMA}})
    llm = {"answer": json.loads(r.output_text), **usage(r)}
    plain = "\n".join(t for _, _, t in rows)  # Language reads the text alone; it has no use for the IDs
    j = Tools().job([{"id": "day", "language": "en", "text": plain}],
                    [{"kind": "ExtractiveSummarization", "taskName": "extract", "parameters": {"sentenceCount": 3}},
                     {"kind": "AbstractiveSummarization", "taskName": "abstract", "parameters": {"summaryLength": "short"}}])
    out = {t["taskName"]: t["results"]["documents"][0] for t in j["tasks"]["items"]}
    return {"deployment": DEPLOYMENT, "kind": "digest", "day": "2026-12-22", "messages": len(rows),
            "characters": len(plain), "message_ids": [m for m, _, _ in rows], "llm": llm,
            "extractive": [s["text"] for s in out["extract"]["sentences"]],
            "abstractive": [s["text"] for s in out["abstract"]["summaries"]]}


# ---------------------------------------------------------------- checks
def score(path):
    run = json.loads(open(path, encoding="utf-8").read())
    city_list = cities()
    rows = {m: (lang, topic, t) for m, lang, topic, t in sample()}
    s = {"messages": 0, "topic_ok": 0, "flights": 0, "flight_found": 0, "bookings": 0, "booking_found": 0,
         "cities": 0, "city_found": 0}
    for c in run["calls"]:
        _, topic, text = rows[c["message_id"]]
        assert text == c["text"], c["message_id"]             # the data hasn't moved under the run
        t = truth(text, city_list)
        if run["kind"] == "llm":
            got = {k: [e["text"] for e in c["answer"]["entities"] if e["type"] == k] for k in ENTITY_TYPES}
            fl = {d for x in got["flight_number"] for d in re.findall(r"\d+", x)}
            bk, ct = set(got["booking_reference"]), set(got["city_or_airport"])
            s["topic_ok"] += c["answer"]["topic"] == topic
        else:
            nums = {e["text"] for e in c["entities"] if e["category"] == "Quantity"}
            fl = {d for x in nums for d in re.findall(r"\d+", x)}   # found as a number, never as a flight
            bk = {e["text"] for e in c["entities"]} & set(t["booking_references"])
            ct = {e["text"] for e in c["entities"] if e["category"] == "Location"}
        s["messages"] += 1
        s["flights"] += len(t["flight_numbers"])
        s["flight_found"] += len(set(t["flight_numbers"]) & fl)
        s["bookings"] += len(t["booking_references"])
        s["booking_found"] += len(set(t["booking_references"]) & bk)
        s["cities"] += len(t["cities"])
        s["city_found"] += sum(any(c_ in x or x in c_ for x in ct) for c_ in t["cities"])
    if run["kind"] == "llm":
        s["input_tokens"] = sum(c["input_tokens"] for c in run["calls"])
        s["output_tokens"] = sum(c["output_tokens"] for c in run["calls"])
    return s


def mix():
    with connect() as con:
        rows = con.sql(MIX).fetchall()
    total = sum(n for _, n in rows)
    return {"messages": total, "shares": {t: round(n / total, 4) for t, n in rows}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["mix", "llm", "language", "digest", "score"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--save")
    a = ap.parse_args()
    if a.what == "mix":
        print(json.dumps(mix(), indent=1))
        return
    if a.what == "score":
        for f in a.files:
            print(f, json.dumps(score(f)))
        return
    result = {"llm": run_llm, "language": run_language, "digest": run_digest}[a.what]()
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(json.dumps(result, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
