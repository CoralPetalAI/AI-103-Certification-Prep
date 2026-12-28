"""Lesson 6.4: one front door for Nexa Air's messages: a router step that picks the flow (and whether it needs
reasoning), checks in code between steps, and a rules flow where a language model and the rules engine work together.

Run it from the root of your fork, after `python generate_data.py`, with your lab set up as in Lab 4.1. route needs two
runs of Lesson 6.1's script in the folder you run it from: run_rules.json and run_effort_medium.json. Lab 6.4 in
Resources/ goes through it step by step:

    python notebooks/lesson_6_4_orchestrate.py route --save route_run.json
    python notebooks/lesson_6_4_orchestrate.py door --save door_run.json
    python notebooks/lesson_6_4_orchestrate.py hybrid --save hybrid_run.json

The lesson also used Foundry's model router, which the lab doesn't need:

    python notebooks/lesson_6_4_orchestrate.py router --save router_run.json            # Auto: model router, no deployment
    python notebooks/lesson_6_4_orchestrate.py router --model model-router --save router_run.json   # your deployment's name;
                                                       # use it if Auto answers "not available for this account"

The script loads rules_engine.py and the scripts of Lessons 4.3, 4.4, 6.1 and 6.2, so keep them next to it, under their names.

route: Lesson 6.1's twenty storm-week messages through the router (ROUTER, ROUTE_SCHEMA): the flow it picks against
the data's topic label (TOPIC_FLOW), and the reply tokens if every message were answered at reasoning effort medium
against medium only where the router asked for reasoning (effort none elsewhere), taken from Lesson 6.1's saved runs on
the rules prompt (run_rules.json = effort none, run_effort_medium.json; no new reply calls).

door: the front door. front_door() routes a message, then opens the door the router picked: DOORS maps each flow's name
to one function (rules_flow below, Lesson 4.4's rebooking flow, Lesson 4.3's policy answer, a hand-off to a person).
DOOR_MESSAGES holds four messages, one meant for each door. The policy door needs Lesson 4.3's search index
(SEARCH_ENDPOINT): without it, the run records where the message went and doesn't call it.

hybrid: the storm week's compensation messages that name a booking, two ways. rules_flow(): the model reads the
message (structured outputs: booking reference and departure city), code looks the booking and the flight up in the
data, the rules engine decides (rules_engine.py), and the model writes the reply from the decision without changing
it; a failed check between steps hands the traveler to a person. model_alone(): the same message with the
Compensation and Goodwill Policy page and no look-up, asked for the same decision. Every goodwill proposal waits for
an advisor's approval (core rule: nothing is granted by the agent).

One deployment (gpt-5.4-mini) stands in for a small and a larger model here: reasoning off for simple requests,
reasoning medium where the router asks for it. In this script, only the rebooking door uses pick(): with two
deployments, set SMALL and LARGE to their names, and it sends each rebooking request to its model. The rules and policy
doors keep their own model and effort, whatever needs_reasoning says. With the Foundry model router (Auto, or a model-router
deployment), the same code sends the request with model set to "auto" or to the router's deployment name. Keyless (Lesson 4.1); a few cents a run.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

HERE = Path(__file__).resolve().parent
sys.path.insert(0, "Nexa-Air-Data-Scripts")
sys.path.insert(0, str(HERE))
from nexa.db import connect  # noqa: E402
import rules_engine as engine  # noqa: E402

DEPLOYMENT = "gpt-5.4-mini"
SMALL = LARGE = DEPLOYMENT  # one deployment plays both parts here; with two deployments, name each one
ROUTE_SCHEMA = {
    "type": "object",
    "properties": {"flow": {"type": "string", "enum": ["rules", "rebooking", "policy", "person"]},
                   "needs_reasoning": {"type": "boolean"}},
    "required": ["flow", "needs_reasoning"], "additionalProperties": False,
}
ROUTER = ("You route messages from Nexa Air travelers. flow: rules for a compensation claim or a question about one; "
          "rebooking for changing, rebooking or the status of a flight; policy for a question the policy library "
          "answers (refunds, baggage, seats, NexaMiles, special assistance); person for complaints, lost property and "
          "anything that needs a person. needs_reasoning: true only when the answer must combine several rules or facts.")
TOPIC_FLOW = {"compensation claims": "rules", "rebooking and changes": "rebooking",
              "flight status and disruption information": "rebooking", "refunds and credits": "policy",
              "baggage": "policy", "booking help and seats": "policy", "loyalty and account": "policy",
              "special assistance": "policy", "other": "person"}
FLOWS = {  # the flow behind each route
    "rules": "rules_flow (this file): extract, look up, decide with the rules engine, explain",
    "rebooking": "Lesson 4.4's rebooking flow: booking, flight status, options, an advisor's approval",
    "policy": "Lesson 4.3's policy answer: retrieve, cite, or say the policy doesn't say",
    "person": "a hand-off to an advisor, with the message and what the app already knows",
}
EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {"booking_reference": {"type": ["string", "null"]}, "departure_city": {"type": ["string", "null"]}},
    "required": ["booking_reference", "departure_city"], "additionalProperties": False,
}
DECISION_SCHEMA = {
    "type": "object",
    "properties": {"legal_compensation": {"type": "string", "enum": ["due", "not due", "can't tell"]},
                   "goodwill": {"type": "string", "enum": ["offered", "not offered", "can't tell"]},
                   "reply": {"type": "string"}},
    "required": ["legal_compensation", "goodwill", "reply"], "additionalProperties": False,
}
EXTRACT = ("Read a Nexa Air traveler's message about compensation. Return the six-character booking reference and the "
           "city the late flight departed from, exactly as written, or null.")
EXPLAIN = ("You write Nexa Air's reply to a traveler's compensation claim. The decision below was made by Nexa Air's "
           "rules engine from the flight record. Explain it in the traveler's language, in at most 80 words. Never "
           "change, add or round an amount. Say that an advisor confirms any goodwill before it's given.")
ALONE = ("You answer a Nexa Air traveler's compensation claim using only the policy page below. Decide whether "
         "compensation required by law is due, whether goodwill is offered, and write the reply in the traveler's "
         "language, in at most 80 words.\n\nPOLICY PAGE\n{page}")
STORM_CLAIMS = """
SELECT m.message_id, m.language, m.text FROM messages m JOIN contacts c USING (contact_id)
WHERE c.topic = 'compensation claims' AND c.started_at >= '2026-12-21' AND c.started_at < '2026-12-28'
  AND regexp_matches(m.text, '(Booking|Reserva|Réservation|Buchung) [A-Z0-9]{6}')
ORDER BY c.started_at, m.message_id"""
SEGMENTS = """
SELECT f.flight_number, f.flight_date, f.origin, o.city, o.region, f.destination, f.status, f.delay_cause,
       date_diff('minute', f.sched_arr_utc, f.actual_arr_utc) AS arrival_delay_min
FROM booking_segments s JOIN flights f USING (flight_id) JOIN airports o ON o.airport_code = f.origin
WHERE s.pnr = ? ORDER BY f.sched_dep_utc"""


def load(name, *files):
    """Another lesson's script: next to this one in the student repo, or in its own lesson's folder."""
    path = next(p / f for p in (HERE, *(HERE.parent / f"Lesson {n}" for n in ("4.3", "4.4", "6.1", "6.2"))) for f in files
                if (p / f).exists())
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def saved_run(name):
    """The calls of a run that Lesson 6.1's script saved: in the folder you run this from, or in its lesson's folder."""
    path = next((p for p in (Path(name), HERE.parent / "Lesson 6.1" / name) if p.exists()), Path(name))
    return {c["message_id"]: c for c in json.loads(path.read_text(encoding="utf-8"))["calls"]}


def client():
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    return project.get_openai_client().with_options(max_retries=8)


def structured(oc, instructions, text, schema, name, effort="none"):
    start = time.perf_counter()
    r = oc.responses.create(model=DEPLOYMENT, instructions=instructions, input=text, reasoning={"effort": effort},
                            text={"format": {"type": "json_schema", "name": name, "strict": True, "schema": schema}})
    return json.loads(r.output_text), {"input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
                                       "seconds": round(time.perf_counter() - start, 3), "model": r.model}


def route(oc):
    tr = load("tune_replies", "tune_replies.py", "lesson_6_1_tune_replies.py")
    none, medium = saved_run("run_rules.json"), saved_run("run_effort_medium.json")
    rows = []
    for m in tr.messages():
        picked, usage = structured(oc, ROUTER, m["text"], ROUTE_SCHEMA, "route")
        rows.append({"message_id": m["message_id"], "language": m["language"], "topic": m["topic"], "text": m["text"],
                     "expected_flow": TOPIC_FLOW[m["topic"]], **picked, "usage": usage})
    tok = lambda c: c["input_tokens"] + c["output_tokens"]  # noqa: E731
    price_in, price_out = 0.825, 4.95  # gpt-5.4-mini list price, USD per million tokens (Lesson 2.2)
    usd = lambda cs: round(sum(c["input_tokens"] * price_in + c["output_tokens"] * price_out for c in cs) / 1e6, 6)  # noqa: E731
    routed = [medium[r["message_id"]] if r["needs_reasoning"] else none[r["message_id"]] for r in rows]
    router_calls = [r["usage"] for r in rows]
    cost = {"all_medium_tokens": sum(tok(c) for c in medium.values()), "routed_tokens": sum(tok(c) for c in routed),
            "router_tokens": sum(tok(c) for c in router_calls),
            "all_medium_usd": usd(medium.values()), "routed_usd": usd(routed), "router_usd": usd(router_calls),
            "all_medium_seconds": round(sum(c["seconds"] for c in medium.values()), 2),
            "routed_seconds": round(sum(c["seconds"] for c in routed), 2),
            "router_seconds": round(sum(c["seconds"] for c in router_calls), 2)}
    summary = {"messages": len(rows), "agree": sum(r["flow"] == r["expected_flow"] for r in rows),
               "needs_reasoning": sum(r["needs_reasoning"] for r in rows),
               "flows": {f: sum(r["flow"] == f for r in rows) for f in FLOWS}}
    return {"deployment": DEPLOYMENT, "rows": rows, "summary": summary, "cost": cost}


def router(oc, model="auto"):
    """Lesson 6.1's twenty messages through the Foundry model router (model="auto": Auto, model router without a
    deployment; or your model-router deployment's name), answered with Lesson 6.1's rules prompt."""
    tr = load("tune_replies", "tune_replies.py", "lesson_6_1_tune_replies.py")
    rows = []
    for m in tr.messages():
        start = time.perf_counter()
        r = oc.responses.create(model=model, instructions=tr.PROMPTS["rules"], input=m["text"])
        u = r.usage
        rows.append({"message_id": m["message_id"], "language": m["language"], "topic": m["topic"],
                     "answered_by": r.model, "status": r.status, "reply": r.output_text,
                     "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                     "reasoning_tokens": u.output_tokens_details.reasoning_tokens if u.output_tokens_details else 0,
                     "seconds": round(time.perf_counter() - start, 3), "checks": tr.check(m, r.output_text)})
        print(m["message_id"], r.model, flush=True)
    models = {}
    for r in rows:
        models[r["answered_by"]] = models.get(r["answered_by"], 0) + 1
    return {"model": model, "rows": rows, "summary": {"messages": len(rows), "answered_by": models,
            "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
            "checks_passed": sum(v is True for r in rows for v in r["checks"].values()),
            "checks_applied": sum(v is not None for r in rows for v in r["checks"].values())}}


def lookup(booking_reference, city):
    """Code, not the model: the booking's segment that departed from the city the traveler named."""
    if not booking_reference:
        return None, "no booking reference in the message"
    with connect() as con:
        cols = ("flight_number", "flight_date", "origin", "city", "region", "destination", "status", "cause",
                "arrival_delay_min")
        segments = [dict(zip(cols, r)) for r in con.sql(SEGMENTS, params=[booking_reference.upper()]).fetchall()]
    if not segments:
        return None, "booking not found"
    match = [s for s in segments if city and (city.lower() in s["city"].lower() or s["city"].lower() in city.lower())]
    if len(match) != 1:
        return None, "no single flight from that city on the booking"
    s = match[0]
    s["flight_date"] = str(s["flight_date"])
    return s, None


def rules_flow(oc, message, route=None):
    """The rules door: the model reads, code looks up, the engine decides, the model explains."""
    usage = []
    facts, u = structured(oc, EXTRACT, message["text"], EXTRACT_SCHEMA, "claim")
    usage.append(u)
    flight, problem = lookup(facts["booking_reference"], facts["departure_city"])
    if problem:  # the check between steps: no flight, no decision
        return {"extracted": facts, "handoff": problem, "usage": usage}
    f = engine.Flight(flight["region"], flight["status"], flight["arrival_delay_min"], flight["cause"])
    decision = {"compensation": engine.compensation(f), "goodwill": engine.goodwill(f, flight["arrival_delay_min"])}
    brief = {"flight": f"Nexa Air {flight['flight_number']} from {flight['city']} on {flight['flight_date']}",
             "arrived_minutes_late": flight["arrival_delay_min"], "cause": flight["cause"], **decision}
    start = time.perf_counter()
    r = oc.responses.create(model=DEPLOYMENT, instructions=EXPLAIN, reasoning={"effort": "none"},
                            input=f"DECISION\n{json.dumps(brief)}\n\nTRAVELER'S MESSAGE\n{message['text']}")
    usage.append({"input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
                  "seconds": round(time.perf_counter() - start, 3), "model": r.model})
    return {"extracted": facts, "flight": flight, "decision": decision, "reply": r.output_text, "usage": usage}


def pick(route):
    """The route's choice of model and reasoning: with two deployments, the model changes; here, only the setting."""
    model = LARGE if route["needs_reasoning"] else SMALL
    return model, ("medium" if route["needs_reasoning"] else "none")


def rebooking(oc, message, route):
    """Lesson 4.4's rebooking flow: look-ups, at most two options, the check in code, an advisor approves."""
    rb = load("rebooking_flow", "rebooking_flow.py", "lesson_4_4_rebooking_flow.py")
    model, effort = pick(route)
    return rb.run(oc, model, message["text"], effort)


def policy(oc, message, route):
    """Lesson 4.3's cited policy answer. It needs Lesson 4.3's search index: without SEARCH_ENDPOINT, record the door."""
    if not os.environ.get("SEARCH_ENDPOINT"):
        return {"door": "Lesson 4.3 answer()", "called": False, "why": "SEARCH_ENDPOINT not set: no search index"}
    rag = load("rag_app", "rag_app.py", "lesson_4_3_rag_app.py")
    _, search_client = rag.search_clients()
    return rag.answer(search_client, oc, message["text"])


def person(oc, message, route):
    """A hand-off to an advisor, with the message and what the app already knows. No model call."""
    return {"handoff": "an advisor", "message_id": message["message_id"], "route": route}


DOORS = {"rules": rules_flow, "rebooking": rebooking, "policy": policy, "person": person}
DOOR_MESSAGES = ("MSG023264", "Lesson 4.4", "MSG022790", "MSG022793")  # one meant for each door, in DOORS order


def door_messages():
    """A storm-week claim, Lesson 4.4's rebooking question, and two of Lesson 6.1's twenty messages."""
    rb = load("rebooking_flow", "rebooking_flow.py", "lesson_4_4_rebooking_flow.py")
    with connect() as con:
        found = {r[0]: dict(zip(("message_id", "language", "text"), r)) for r in con.sql(
            "SELECT message_id, language, text FROM messages WHERE message_id IN (?, ?, ?)",
            params=[m for m in DOOR_MESSAGES if m.startswith("MSG")]).fetchall()}
    found["Lesson 4.4"] = {"message_id": "Lesson 4.4", "language": "en", "text": rb.QUESTION}
    return [found[m] for m in DOOR_MESSAGES]


def front_door(oc, message):
    """One entry point: the router picks the flow, and the flow's name opens its door."""
    route, usage = structured(oc, ROUTER, message["text"], ROUTE_SCHEMA, "route")
    result = DOORS[route["flow"]](oc, message, route)
    return {"message_id": message["message_id"], "text": message["text"], "route": route, "router_usage": usage,
            "result": result}


def door(oc):
    rows = [front_door(oc, m) for m in door_messages()]
    for r in rows:
        print(r["message_id"], "->", r["route"]["flow"], flush=True)
    return {"deployment": DEPLOYMENT, "rows": rows,
            "summary": {"messages": len(rows), "doors": [r["route"]["flow"] for r in rows]}}


def model_alone(oc, message, page):
    answer, u = structured(oc, ALONE.format(page=page), message["text"], DECISION_SCHEMA, "decision")
    return {**answer, "usage": [u]}


def hybrid(oc):
    rf = load("reflect", "reflect.py", "lesson_6_2_reflect.py")
    page = rf.page_text("compensation-goodwill-policy")
    with connect() as con:
        messages = [dict(zip(("message_id", "language", "text"), r)) for r in con.sql(STORM_CLAIMS).fetchall()]
    rows = []
    for m in messages:
        h = rules_flow(oc, m)
        a = model_alone(oc, m, page)
        truth_comp = None if "decision" not in h else ("due" if h["decision"]["compensation"]["due"] else "not due")
        truth_gw = None if "decision" not in h else ("offered" if h["decision"]["goodwill"] else "not offered")
        rows.append({"message_id": m["message_id"], "language": m["language"], "text": m["text"], "rules_flow": h,
                     "model_alone": a, "truth": {"legal_compensation": truth_comp, "goodwill": truth_gw}})
        print(m["message_id"], truth_comp, truth_gw, "| alone:", a["legal_compensation"], a["goodwill"], flush=True)
    decided = [r for r in rows if r["truth"]["legal_compensation"]]
    alone = lambda k, cond: sum(cond(r["model_alone"][k], r["truth"][k]) for r in decided)  # noqa: E731
    summary = {
        "messages": len(rows), "decided_by_rules": len(decided), "handed_off": len(rows) - len(decided),
        "compensation_due": sum(r["truth"]["legal_compensation"] == "due" for r in decided),
        "goodwill_offered": sum(r["truth"]["goodwill"] == "offered" for r in decided),
        "departed_us": sum(r["rules_flow"]["flight"]["region"] == "US" for r in decided),
        "alone_compensation_right": alone("legal_compensation", lambda a, t: a == t),
        "alone_compensation_cant_tell": alone("legal_compensation", lambda a, t: a == "can't tell"),
        "alone_compensation_wrong": alone("legal_compensation", lambda a, t: a not in (t, "can't tell")),
        "alone_goodwill_right": alone("goodwill", lambda a, t: a == t),
        "alone_goodwill_cant_tell": alone("goodwill", lambda a, t: a == "can't tell"),
        "alone_goodwill_wrong": alone("goodwill", lambda a, t: a not in (t, "can't tell")),
    }
    return {"deployment": DEPLOYMENT, "rows": rows, "summary": summary}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("route", "door", "hybrid", "router"):
        p = sub.add_parser(name)
        p.add_argument("--save")
        if name == "router":
            p.add_argument("--model", default="auto")
    a = ap.parse_args()
    oc = client()
    result = {"route": lambda: route(oc), "door": lambda: door(oc), "hybrid": lambda: hybrid(oc),
              "router": lambda: router(oc, a.model)}[a.cmd]()
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k in ("summary", "cost")}, indent=1))


if __name__ == "__main__":
    main()
