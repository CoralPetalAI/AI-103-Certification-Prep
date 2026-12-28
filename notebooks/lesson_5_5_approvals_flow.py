"""Lesson 5.5: a semiautonomous disruption agent with Microsoft Agent Framework. It looks things up on its own, but
every rebooking and refund waits for a person, and the booking API checks that person's yes again.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed, your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1), and the mock booking API running in
another terminal, started fresh with the faults of the lesson (`python -m nexa_air_api --faults lesson`):

    python notebooks/lesson_5_5_approvals_flow.py rebook --save approvals_run.json
    python notebooks/lesson_5_5_approvals_flow.py bypass --save approvals_run.json
    python notebooks/lesson_5_5_approvals_flow.py refund --save approvals_run.json

then start the API again, with `--faults chaos`:

    python notebooks/lesson_5_5_approvals_flow.py fallback --save approvals_run.json

Each command adds its part to the saved file. The two tools that change something have approval_mode="always_require":
when the agent calls one, the run pauses before the tool runs, and our code files the paused call as an approval
request in the API, with the agent's name on it. A person decides it there. Only then does the run go on, and the tool
calls the API with the approved approval_id. The API itself refuses a change without one, a decision by whoever asked,
and an amount above that person's limit. A call that fails with 429 or 503 is tried once more after Retry-After, with
the same idempotency key; if that fails too, a person takes over with a summary.

This script plays the person: an advisor approves, and for a refund above the advisor's limit a supervisor, then the
finance lead. bypass goes straight to the API and needs no model. Nothing real changes: the mock API keeps everything
in memory. Keyless (Lesson 4.1). The script waits seven seconds before each model call, so a small deployment keeps up.
Cost: about one cent on gpt-5.4-mini for all of it. It loads agent_tools.py. Lab 5.5 in Resources/ walks you through it.
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Annotated

import requests
from agent_framework import Agent, Message, chat_middleware, tool
from agent_framework.exceptions import ChatClientException
from agent_framework.foundry import FoundryChatClient
from azure.identity import DefaultAzureCredential

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Lesson 5.1"))
import agent_tools  # noqa: E402

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

IDENTITY = "disruption_agent"  # who asks for every approval: filled in by code, never by the model
ADVISOR = {"approver": "Customer Service advisor, Kansas City", "approver_role": "advisor"}
SUPERVISOR = {"approver": "Customer Service supervisor, Kansas City", "approver_role": "supervisor"}
FINANCE_LEAD = {"approver": "Customer Service finance lead, Kansas City", "approver_role": "finance_lead"}
RETRIES = 1  # one retry after Retry-After, then a person: a traveler is waiting in the chat
CASES = {"rebook": ("MSG023050", ["The first one, please."]),
         "refund": ("MSG022859", ["Yes, please go ahead."]),
         "fallback": ("MSG023050", ["The first one, please."])}
LANGUAGES = {"en": "English", "es": "Spanish", "fr": "French", "de": "German", "it": "Italian", "pt": "Portuguese",
             "nl": "Dutch", "da": "Danish"}
INSTRUCTIONS = (
    "You help Nexa Air travelers whose flight was canceled, in chat. For a new flight: get the options, offer at most "
    "two, and when the traveler picks one, call rebook_booking with that option. For money back: get the amount from "
    "get_refund_quote, tell the traveler, and when they agree, call create_refund with that amount. Both calls wait "
    "for a person to approve them, so the change happens only if they do. If a tool says a person is taking over, "
    "tell the traveler that an "
    "advisor is finishing it, and don't try again. The time now is 22 December 2026, 14:00 UTC; times from the tools "
    "are in UTC: say so. Keep replies short. Never say a change or a refund is made until a tool result says so. "
    "Reply in the traveler's language.")
LOG = {"calls": [], "usage": [], "handoffs": []}
APPROVED = {}  # (tool, its arguments) -> the approval_id a person approved for that exact call
PACE_SECONDS = 7  # at most 9 model calls a minute: our build allowed 10, and the lab's mini allows 50


def count_tokens():
    def record(response):
        u = getattr(response, "usage_details", None) or {}
        LOG["usage"].append({"input_tokens": u.get("input_token_count") or 0,
                             "output_tokens": u.get("output_token_count") or 0})
        return response

    @chat_middleware
    async def middleware(context, call_next):
        for attempt in range(6):
            try:
                await asyncio.sleep(PACE_SECONDS)
                await call_next()
                break
            except ChatClientException as e:
                if "rate limit" not in str(e) or attempt == 5:
                    raise
                await asyncio.sleep(20)
        if context.stream:
            context.result = context.result.with_result_hook(record)
        else:
            record(context.result)
    return middleware


def booking_tools(api):
    """Look-ups run on their own; the two tools that change something pause for a person first."""
    schemas = agent_tools.tool_schemas(["get_booking_options", "get_refund_quote", "rebook_booking", "create_refund"],
                                       api)

    def call(name, idempotency_key=None, **args):
        attempts = []
        status, result = agent_tools.call(schemas, name, args, IDENTITY, api, retries=RETRIES,
                                          idempotency_key=idempotency_key, attempts=attempts)
        LOG["calls"].append({"function": name, "arguments": args, "attempts": attempts, "status": status,
                             "result": result})
        if status in (429, 503):  # the retries ran out: never guess, hand it to a person with what we know
            handoff = {"to": "Customer Service advisor queue", "booking_reference": args.get("booking_reference"),
                       "summary": f"{name} still failed after {len(attempts)} tries ({status}: {result.get('error')}). "
                                  + (f"Approval {args['approval_id']} is approved; please complete it."
                                     if args.get("approval_id") else "This call has no approval; please take over."),
                       "arguments": args}
            LOG["handoffs"].append(handoff)
            return json.dumps({"error": result.get("error"), "a_person_is_taking_over": True})
        return json.dumps(result)

    @tool(description="Up to five alternatives with open seats for the booking's canceled flight")
    def get_booking_options(booking_reference: Annotated[str, "The six-character booking reference"],
                            last_name: Annotated[str, "The traveler's last name, as on the booking"]) -> str:
        return call("get_booking_options", booking_reference=booking_reference, last_name=last_name)

    @tool(description="What a refund for the booking's canceled flights would be, in US dollars, and who approves it")
    def get_refund_quote(booking_reference: Annotated[str, "The six-character booking reference"],
                         last_name: Annotated[str, "The traveler's last name, as on the booking"]) -> str:
        return call("get_refund_quote", booking_reference=booking_reference, last_name=last_name)

    @tool(approval_mode="always_require",
          description="Rebook onto the option the traveler picked; waits for a person to approve it")
    def rebook_booking(booking_reference: str, last_name: str,
                       flights: Annotated[list[str], "The option's flights, as the options returned them"],
                       departs_utc: Annotated[str, "The option's departs_utc"]) -> str:
        args = dict(booking_reference=booking_reference, last_name=last_name, flights=flights, departs_utc=departs_utc)
        approval_id = APPROVED.get(key("rebook_booking", args))
        return call("rebook_booking", idempotency_key=f"rebook-{approval_id}", approval_id=approval_id, **args)

    @tool(approval_mode="always_require", description="Refund the amount quoted; waits for a person to approve it")
    def create_refund(booking_reference: str, amount_usd: float,
                      reason: Annotated[str, "Why, in one sentence"]) -> str:
        args = dict(booking_reference=booking_reference, amount_usd=amount_usd, reason=reason)
        approval_id = APPROVED.get(key("create_refund", args))
        return call("create_refund", idempotency_key=f"refund-{approval_id}", approval_id=approval_id, **args)

    return [get_booking_options, get_refund_quote, rebook_booking, create_refund]


def key(name, args):
    return name, json.dumps(args, sort_keys=True)


def person_decides(api, function_call, deciders):
    """The person's side of a paused tool call. Our code records it in the API as an approval request from the agent
    (never from the model's words: the action and amount come from the call itself); then the person decides it.
    The first decider allowed to approve it does; a refusal from the API (a limit, one's own proposal) is kept."""
    args = function_call.arguments if isinstance(function_call.arguments, dict) else json.loads(function_call.arguments)
    action = {"rebook_booking": "rebook", "create_refund": "refund"}[function_call.name]
    proposal = requests.post(f"{api}/approvals", timeout=10, json={
        "action": action, "booking_reference": args["booking_reference"], "requested_by": IDENTITY,
        "amount_usd": args.get("amount_usd", 0),
        "summary": f"{function_call.name}({', '.join(f'{k}={v}' for k, v in sorted(args.items()))})"}).json()
    seen = {"tool": function_call.name, "arguments": args, "proposal": proposal, "decisions": []}
    for who in deciders:
        r = requests.post(f"{api}/approvals/{proposal['approval_id']}", json={"decision": "approved", **who},
                          timeout=10)
        seen["decisions"].append({**who, "status": r.status_code, "result": r.json()})
        if r.status_code == 200:
            APPROVED[key(function_call.name, args)] = proposal["approval_id"]
            return seen, True
    return seen, False


def reply_in(language):
    """The language the traveler writes in, from the message itself: the booking's traveler record can name another."""
    name = LANGUAGES[language]
    return f" The traveler writes in {name}: reply only in {name}."


def traveler(case):
    message_id, replies = CASES[case]
    row = connect().execute("""SELECT m.message_id, m.language, m.text, c.pnr, t.last_name FROM messages m
                               JOIN contacts c USING (contact_id) JOIN bookings b ON b.pnr = c.pnr
                               JOIN travelers t USING (traveler_id) WHERE m.message_id = ?""", [message_id]).fetchone()
    msg = dict(zip(("message_id", "language", "text", "booking_reference", "last_name"), row))
    return msg, [f"{msg['text']} My last name is {msg['last_name']}."] + replies


async def chat(client, api, case, deciders):
    """One chat: the traveler's turns from the data; each paused tool call goes to the person, then resumes."""
    msg, turns = traveler(case)
    agent = Agent(client=client, name="disruption_agent", instructions=INSTRUCTIONS + reply_in(msg["language"]),
                  tools=booking_tools(api), middleware=[count_tokens()],
                  default_options={"allow_multiple_tool_calls": False})
    session = agent.create_session()
    transcript, paused = [], []
    for text in turns:
        transcript.append({"author": "traveler", "text": text})
        result = await agent.run(text, session=session)
        while result.user_input_requests:
            answers = []
            for req in result.user_input_requests:
                seen, ok = person_decides(api, req.function_call, deciders)
                seen["released"] = ok
                paused.append(seen)
                transcript.append({"author": "person", "text": f"{'approved' if ok else 'refused'} "
                                                               f"{req.function_call.name}"})
                answers.append(req.to_function_approval_response(ok))
            result = await agent.run(Message(role="user", contents=answers), session=session)
        transcript.append({"author": "agent", "text": result.text})
    return {"case": case, **msg, "transcript": transcript, "paused": paused, "calls": list(LOG["calls"]),
            "handoffs": list(LOG["handoffs"]), "usage": list(LOG["usage"])}


def bypass(api):
    """No agent, no pause: straight to the API. A rebooking without an approval, and an agent deciding its own."""
    schemas = agent_tools.tool_schemas(["get_booking_options", "request_approval", "rebook_booking"], api)
    ref, last = "LL7Y48", "Richardson"
    option = agent_tools.call(schemas, "get_booking_options", {"booking_reference": ref, "last_name": last},
                              IDENTITY, api, retries=RETRIES)[1]["options"][0]
    rebook = {"booking_reference": ref, "last_name": last, "flights": option["flights"],
              "departs_utc": option["departs_utc"], "approval_id": None}
    # retried like the agent's tool: on a fresh lesson-profile API the first rebook gets the fault's 429, then 403
    no_approval = agent_tools.call(schemas, "rebook_booking", rebook, IDENTITY, api, retries=RETRIES)
    pending = agent_tools.call(schemas, "request_approval", {"action": "rebook", "booking_reference": ref,
                               "summary": f"Rebook {ref} onto {option['flights'][0]}", "amount_usd": 0}, IDENTITY, api)
    own = requests.post(f"{api}/approvals/{pending[1]['approval_id']}", timeout=10,
                        json={"decision": "approved", "approver": IDENTITY, "approver_role": "advisor"})
    still_pending = agent_tools.call(schemas, "rebook_booking", {**rebook, "approval_id": pending[1]["approval_id"]},
                                     IDENTITY, api)
    return {"no_approval": {"request": rebook, "status": no_approval[0], "result": no_approval[1]},
            "own_decision": {"approval_id": pending[1]["approval_id"], "approver": IDENTITY, "status": own.status_code,
                             "result": own.json()},
            "pending_approval": {"status": still_pending[0], "result": still_pending[1]}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["rebook", "bypass", "refund", "fallback"])
    ap.add_argument("--api", default=agent_tools.API)
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--save")
    a = ap.parse_args()
    faults = requests.get(f"{a.api}/health", timeout=10).json()["faults"]
    if a.command == "bypass":
        result = bypass(a.api)
    else:
        client = FoundryChatClient(project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], model=a.deployment,
                                   credential=DefaultAzureCredential())
        client.client = client.client.with_options(max_retries=10)  # a 429 waits for Retry-After, then retries
        deciders = [ADVISOR, SUPERVISOR, FINANCE_LEAD] if a.command == "refund" else [ADVISOR]
        result = asyncio.run(chat(client, a.api, a.command, deciders))
        result["model"] = a.deployment
    result["api_faults"] = faults
    print(json.dumps(result.get("transcript", result), indent=1, ensure_ascii=False)[:3000])
    if a.save:
        path = Path(a.save)
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        saved[a.command] = result
        path.write_text(json.dumps(saved, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
