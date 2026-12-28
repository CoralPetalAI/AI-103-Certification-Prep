"""Lesson 8.4: tailor a language model's output to domain work: compliance summaries of Nexa Air's passenger-rights
pages (US DOT first, then UK261 and EU261) and domain extraction from compensation messages, each with a schema,
rules and examples, measured with checks a script can run.

Run it from the root of your fork, after `python generate_data.py` and Lessons 1.4, 4.1 and 8.1, with your lab set up.
Lab 8.4 in Resources/ goes through it step by step:

    python notebooks/lesson_8_4_domain_outputs.py summaries --save run_summaries.json   # 3 pages x 2 prompts
    python notebooks/lesson_8_4_domain_outputs.py routes --save run_routes.json         # 4 routes, one question
    python notebooks/lesson_8_4_domain_outputs.py extract --save run_extract.json       # 20 messages x 2 prompts
    python notebooks/lesson_8_4_domain_outputs.py score run_summaries.json run_routes.json run_extract.json

summaries: each page summarized twice, with a plain prompt and with the domain prompt (a strict schema, every rule
with the page's own section heading, amounts copied exactly, nothing the page doesn't say). The checks: numbers in
the summary that are not on the page, section headings that are not on the page, and length.

routes: the General Counsel's question for four routes (a domestic flight, a departure from the UK, a flight to the
EU and a departure from the EU): which rules apply, and what a traveler can claim for a 5-hour late arrival caused
by a technical fault, answered from the three pages. The check: the answer against the rule in the pages (US DOT
rules on every flight; UK261 only on departures from the UK; EU261 only on departures from the EU; Nexa Air is a US
airline). This is a test of the model, not the design: in the app, code decides which rules apply and the amount
(route_truth here, Lesson 6.4's rules engine for a real claim), and the model only points to the section.

extract: the first 20 storm-week messages about compensation claims, extracted into a schema with the instructions
alone and then with rules and three worked examples. The checks: request type, flight number, departure city and
the delay the traveler states, against the message's own words (patterns in TRUTH). A claim that names only a
flight gets its departure city, and so its rules, from the flights table (flight_route), never from the model.

You sign in with `az login`, no key in the code. It loads lesson_8_1_extract_messages.py from this folder for its
sign-in. Cost of the whole lab: under ten cents (the pages are long inputs).
"""
import argparse
import functools
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("lesson_8_1", HERE.parent / "Lesson 8.1" / "extract_messages.py")
if not Path(_spec.origin).exists():
    _spec = importlib.util.spec_from_file_location("lesson_8_1", HERE / "lesson_8_1_extract_messages.py")
l81 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(l81)

DEPLOYMENT = "gpt-5.4-mini"
PAGES = ["passenger-rights-us-dot", "passenger-rights-uk261", "passenger-rights-eu261"]   # US DOT first
ROUTES = [("Kansas City", "Los Angeles"), ("Manchester", "Raleigh-Durham"), ("Raleigh-Durham", "Paris"),
          ("Rome", "Raleigh-Durham")]
QUESTION = ("A traveler on Nexa Air's flight from {a} to {b} arrived 5 hours late because of a technical fault. "
            "Which passenger-rights rules apply to this flight, and what compensation can the traveler claim?")


def page_text(name):
    """The page as plain text, headings kept on their own lines."""
    raw = open(f"Datasets/documents/policy/{name}.html", encoding="utf-8").read()
    raw = re.sub(r"<(script|style|title)[^>]*>.*?</\1>", " ", raw, flags=re.S)
    raw = re.sub(r"</(p|h1|h2|h3|li|tr)>", "\n", raw)
    raw = re.sub(r"</t[dh]>", " | ", raw)
    return re.sub(r"\n\s*\n+", "\n", html.unescape(re.sub(r"<[^>]+>", "", raw))).strip()


def headings(name):
    raw = open(f"Datasets/documents/policy/{name}.html", encoding="utf-8").read()
    return [html.unescape(re.sub(r"<[^>]+>", "", h)).strip() for h in re.findall(r"<h[23]>(.*?)</h[23]>", raw, re.S)]


# ---------------------------------------------------------------- compliance summaries
PLAIN = "Summarize this page for Nexa Air's customer service advisors."
DOMAIN = (
    "You write compliance summaries of Nexa Air's passenger-rights pages for advisors, for the General Counsel.\n"
    "Rules:\n"
    "1. State only what the page says. Never add a rule, a number or an amount the page doesn't state.\n"
    "2. Copy every amount and time limit exactly as the page writes it.\n"
    "3. Give each rule the page's own section heading, word for word.\n"
    "4. One rule per item, at most 30 words, plain English.\n"
    "5. In not_covered, list what the page says the rules don't cover.")
SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "applies_to": {"type": "string"},
        "rules": {"type": "array", "items": {
            "type": "object",
            "properties": {"topic": {"type": "string", "enum": ["refund", "compensation", "care", "baggage", "other"]},
                           "rule": {"type": "string"}, "amount": {"type": ["string", "null"]},
                           "section": {"type": "string"}},
            "required": ["topic", "rule", "amount", "section"], "additionalProperties": False}},
        "not_covered": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["applies_to", "rules", "not_covered"], "additionalProperties": False,
}


def oc():
    return l81.project_client().get_openai_client().with_options(max_retries=8)


def run_summaries():
    client, out = oc(), []
    for name in PAGES:
        text = page_text(name)
        r1 = client.responses.create(model=DEPLOYMENT, instructions=PLAIN, input=text, reasoning={"effort": "none"})
        r2 = client.responses.create(
            model=DEPLOYMENT, instructions=DOMAIN, input=text, reasoning={"effort": "none"},
            text={"format": {"type": "json_schema", "name": "compliance_summary", "strict": True,
                             "schema": SUMMARY_SCHEMA}})
        out.append({"page": name, "page_text": text, "plain": {"text": r1.output_text, **l81.usage(r1)},
                    "domain": {"answer": json.loads(r2.output_text), **l81.usage(r2)}})
        print(name, flush=True)
    return {"kind": "summaries", "deployment": DEPLOYMENT, "pages": out}


# ---------------------------------------------------------------- the General Counsel's question, per route
ROUTE_SCHEMA = {
    "type": "object",
    "properties": {
        "rules_that_apply": {"type": "array", "items": {"type": "string", "enum": ["US DOT", "UK261", "EU261"]}},
        "compensation": {"type": ["string", "null"], "description": "the amount exactly as the page writes it, or null"},
        "section": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["rules_that_apply", "compensation", "section", "reason"], "additionalProperties": False,
}


def run_routes():
    client = oc()
    pages = "\n\n".join(f"=== {n}\n{page_text(n)}" for n in PAGES)
    calls = []
    for a, b in ROUTES:
        r = client.responses.create(
            model=DEPLOYMENT, instructions=DOMAIN + "\nAnswer the advisor's question from these pages:\n" + pages,
            input=QUESTION.format(a=a, b=b), reasoning={"effort": "none"},
            text={"format": {"type": "json_schema", "name": "route_answer", "strict": True, "schema": ROUTE_SCHEMA}})
        calls.append({"route": [a, b], "answer": json.loads(r.output_text), **l81.usage(r)})
        print(a, b, calls[-1]["answer"]["compensation"], flush=True)
    return {"kind": "routes", "deployment": DEPLOYMENT, "calls": calls}


@functools.cache
def countries():
    with connect() as con:
        return dict(con.sql("SELECT city, country FROM airports").fetchall())


def route_truth(a, b):
    """The pages' rule: US DOT on every flight; UK261 on departures from the UK; EU261 on departures from the EU.
    A 5-hour late arrival on a transatlantic flight: £520 under UK261, €600 under EU261 (the pages' tables)."""
    country = countries()
    eu = {"Netherlands", "Spain", "Belgium", "Denmark", "Ireland", "Germany", "Portugal", "Italy", "France"}
    rules = ["US DOT"] + (["UK261"] if country[a] == "United Kingdom" else []) + (["EU261"] if country[a] in eu else [])
    amount = "£520" if "UK261" in rules else "€600" if "EU261" in rules else None
    return rules, amount


# ---------------------------------------------------------------- domain extraction
EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "request": {"type": "string", "enum": ["new_claim", "appeal", "status", "follow_up"]},
        "flight_number": {"type": ["integer", "null"]},
        "departure_city": {"type": ["string", "null"]},
        "stated_delay_hours": {"type": ["number", "null"]},
        "booking_reference": {"type": ["string", "null"]},
    },
    "required": ["request", "flight_number", "departure_city", "stated_delay_hours", "booking_reference"],
    "additionalProperties": False,
}
ZERO = "Extract the fields of this Nexa Air compensation message."
FEW = (
    "You extract compensation requests from Nexa Air travelers' messages for the claims team.\n"
    "Rules:\n"
    "- request: new_claim when the traveler asks for compensation; appeal when they contest a refusal; status when "
    "they ask how long a decision takes; follow_up for anything after a decision (thanks, receipts, bank details).\n"
    "- flight_number: the digits after 'Nexa Air', or null.\n"
    "- departure_city: only the city the traveler says the flight left from (after 'from', 'desde', 'de', 'aus'); "
    "never a destination; null if not stated.\n"
    "- stated_delay_hours: the number of hours the traveler states ('more than four hours' is 4); null if none.\n"
    "- booking_reference: the six-character code, or null.\n"
    "Examples:\n"
    "Message: My flight from Denver arrived more than four hours late and I want my compensation. Booking K2LM8P.\n"
    '{"request": "new_claim", "flight_number": null, "departure_city": "Denver", "stated_delay_hours": 4, '
    '"booking_reference": "K2LM8P"}\n'
    "Message: You turned down my compensation claim for Nexa Air 88. I want to know exactly why.\n"
    '{"request": "appeal", "flight_number": 88, "departure_city": null, "stated_delay_hours": null, '
    '"booking_reference": null}\n'
    "Message: Thanks, the compensation arrived today. Can you send me a receipt for my records? Q7RT2B\n"
    '{"request": "follow_up", "flight_number": null, "departure_city": null, "stated_delay_hours": null, '
    '"booking_reference": "Q7RT2B"}')
EXTRACT_SAMPLE = """
SELECT m.message_id, m.language, m.text FROM messages m JOIN contacts c USING (contact_id)
WHERE c.topic = 'compensation claims' AND c.started_at >= '2026-12-21' AND c.started_at < '2026-12-28'
ORDER BY c.started_at, m.message_id LIMIT 20"""
TRUTH = [  # the message's own words → the request type (the templates' phrasings in English and Spanish)
    (r"turned down my compensation claim|rechaz", "appeal"),
    (r"How long does it take|cuánto tarda", "status"),
    (r"Appreciate the quick reply|Thanks, the compensation arrived|Gracias", "follow_up"),
    (r"compensation|compensación", "new_claim"),
]
WORDS = {"four": 4, "five": 5, "cuatro": 4, "cinco": 5}


def truth_fields(text):
    request = next(kind for p, kind in TRUTH if re.search(p, text, re.I))
    f = re.search(r"Nexa Air (\d+)", text)
    city = re.search(r"\b(?:from|desde) ([A-Z][\w.-]*(?: [A-Z][\w.-]*)*?)(?= arrived| llegó)", text)
    hours = re.search(r"(four|five|cuatro|cinco) (?:hours|horas)", text)
    b = re.search(r"\b(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b", text)
    return {"request": request, "flight_number": int(f[1]) if f else None, "departure_city": city[1] if city else None,
            "stated_delay_hours": WORDS[hours[1]] if hours else None, "booking_reference": b[0] if b else None}


def extract_rows():
    with connect() as con:
        return con.sql(EXTRACT_SAMPLE).fetchall()


@functools.cache
def routes_by_flight():
    """Every Nexa Air flight number and the cities it flies between: one pass over the flights table."""
    with connect() as con:
        rows = con.sql("""SELECT DISTINCT f.flight_number, a.city, d.city FROM flights f
                          JOIN airports a ON a.airport_code = f.origin
                          JOIN airports d ON d.airport_code = f.destination""").fetchall()
    routes = {}
    for number, a, b in rows:
        assert number not in routes, number          # each flight number flies one route
        routes[number] = (a, b)
    return routes


def flight_route(number):
    """What the traveler didn't write, from your data: where a flight number flies. The model extracts; code looks up."""
    return routes_by_flight()[number]


def fill_route(answer):
    """A claim that names only a flight: departure city (and so the rules) from the flights table."""
    if answer["departure_city"] or answer["flight_number"] is None:
        return None
    a, b = flight_route(answer["flight_number"])
    return {"flight_number": answer["flight_number"], "from": a, "to": b, "rules": route_truth(a, b)[0]}


def run_extract():
    client, calls = oc(), []
    for message_id, language, text in extract_rows():
        row = {"message_id": message_id, "language": language, "text": text}
        for name, instructions in (("zero", ZERO), ("few", FEW)):
            r = client.responses.create(
                model=DEPLOYMENT, instructions=instructions, input=text, reasoning={"effort": "none"},
                text={"format": {"type": "json_schema", "name": "claim", "strict": True, "schema": EXTRACT_SCHEMA}})
            row[name] = {"answer": json.loads(r.output_text), **l81.usage(r)}
        calls.append(row)
        print(message_id, flush=True)
    return {"kind": "extract", "deployment": DEPLOYMENT, "calls": calls}


# ---------------------------------------------------------------- checks
AMOUNT = (r"[£€$]\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:hours?|business days|calendar days|days|minutes"
          r"|km|lb|kg|inches|cm)\b")       # money amounts and limits with a unit; list numbers and the like are not


def numbers(text):
    return {re.sub(r"[\s,]", "", n).replace("hour", "hours").replace("hourss", "hours")
            for n in re.findall(AMOUNT, text or "")}


def score(path):
    run = json.loads(open(path, encoding="utf-8").read())
    if run["kind"] == "summaries":
        s = {}
        for p in run["pages"]:
            assert page_text(p["page"]) == p["page_text"], p["page"]
            on_page, heads = numbers(p["page_text"]), set(headings(p["page"]))
            d = p["domain"]["answer"]
            dom_text = " ".join([d["applies_to"]] + [x["rule"] + " " + (x["amount"] or "") for x in d["rules"]]
                                + d["not_covered"])
            s[p["page"]] = {
                "plain_words": len(p["plain"]["text"].split()), "domain_words": len(dom_text.split()),
                "plain_numbers_not_on_page": sorted(numbers(p["plain"]["text"]) - on_page),
                "domain_numbers_not_on_page": sorted(numbers(dom_text) - on_page),
                "page_money": sorted(x for x in on_page if x[0] in "£€$"),
                "plain_money_kept": sorted(x for x in numbers(p["plain"]["text"]) & on_page if x[0] in "£€$"),
                "domain_money_kept": sorted(x for x in numbers(dom_text) & on_page if x[0] in "£€$"),
                "domain_rules": len(d["rules"]),
                "domain_sections_not_on_page": sorted({x["section"] for x in d["rules"]} - heads),
                "domain_sections_without_rule": [h for h in headings(p["page"]) if h not in
                                                 {x["section"] for x in d["rules"]}],
                "plain_cites_sections": sum(h in p["plain"]["text"] for h in heads),
                "tokens": {k: p[w][k] for w in ("plain", "domain") for k in ("input_tokens", "output_tokens")}}
        return s
    if run["kind"] == "routes":
        s = {"routes": 0, "rules_ok": 0, "amount_ok": 0, "calls": []}
        for c in run["calls"]:
            rules, amount = route_truth(*c["route"])
            a = c["answer"]
            ok_r = sorted(a["rules_that_apply"]) == sorted(rules)
            ok_a = (a["compensation"] or None) == amount if amount is None else amount in (a["compensation"] or "")
            s["routes"] += 1
            s["rules_ok"] += ok_r
            s["amount_ok"] += ok_a
            s["calls"].append({"route": c["route"], "truth": [rules, amount], "got": [a["rules_that_apply"],
                               a["compensation"]], "ok": ok_r and ok_a})
        s["input_tokens"] = sum(c["input_tokens"] for c in run["calls"])
        return s
    rows = {m: t for m, _, t in extract_rows()}
    fields = list(EXTRACT_SCHEMA["properties"])
    s = {"messages": len(run["calls"]), **{w: {f: 0 for f in fields} | {"all": 0} for w in ("zero", "few")}}
    for c in run["calls"]:
        assert rows[c["message_id"]] == c["text"], c["message_id"]
        t = truth_fields(c["text"])
        for w in ("zero", "few"):
            a = c[w]["answer"]
            ok = {f: (a[f] == t[f]) if f != "departure_city" else ((a[f] or "").lower() == (t[f] or "").lower())
                  for f in fields}
            for f in fields:
                s[w][f] += ok[f]
            s[w]["all"] += all(ok.values())
    for w in ("zero", "few"):
        s[w]["input_tokens"] = sum(c[w]["input_tokens"] for c in run["calls"])
    s["truth_requests"] = {k: sum(truth_fields(c["text"])["request"] == k for c in run["calls"])
                           for k in EXTRACT_SCHEMA["properties"]["request"]["enum"]}
    s["filled_from_flights"] = [dict(message_id=c["message_id"], **f) for c in run["calls"]
                                if (f := fill_route(c["few"]["answer"]))]
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["summaries", "routes", "extract", "score"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--save")
    a = ap.parse_args()
    if a.what == "score":
        for f in a.files:
            print(f, json.dumps(score(f), ensure_ascii=False))
        return
    result = {"summaries": run_summaries, "routes": run_routes, "extract": run_extract}[a.what]()
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(json.dumps(result, ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
