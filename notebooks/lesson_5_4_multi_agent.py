"""Lesson 5.4: split Nexa Air's disruption agent into a triage agent and two specialists, and orchestrate them with
Microsoft Agent Framework: handoff on storm-day messages, a sequential draft-and-review, and a group chat.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed, your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1), and the mock booking API running in
another terminal (`python -m nexa_air_api`):

    python notebooks/lesson_5_4_multi_agent.py show-agents
    python notebooks/lesson_5_4_multi_agent.py handoff --save handoff_run.json
    python notebooks/lesson_5_4_multi_agent.py sequential --save sequential_run.json
    python notebooks/lesson_5_4_multi_agent.py group --save group_run.json

show-agents prints each agent's tools and needs no Azure. The agents run in this process (Agent Framework's
FoundryChatClient on your gpt-5.4-mini deployment); nothing is created in your project. handoff takes three
storm-week traveler messages from the generated data (one rebooking, two refunds, in English, French and German) and
plays the traveler's side from the data, in the traveler's language: when an agent asks, the "traveler" gives the
last name on the booking, then picks the first option or says yes. sequential and group take one more storm-week
rebooking request (Spanish), whose booking has four options, so the "at most two options" rule has something to
check. Every tool call goes to the mock API, so nothing is ever changed: the specialists can only ask for an
approval. Keyless (Lesson 4.1). The script waits seven seconds before each model call, so a small deployment keeps
up. Cost: about two cents on gpt-5.4-mini for all of it. It loads agent_tools.py. Lab 5.4 in Resources/ walks you
through it.
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Annotated, Literal

from agent_framework import Agent, chat_middleware, tool
from agent_framework.exceptions import ChatClientException
from agent_framework.foundry import FoundryChatClient
from agent_framework.orchestrations import GroupChatBuilder, HandoffAgentUserRequest, HandoffBuilder, SequentialBuilder
from azure.identity import DefaultAzureCredential

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Lesson 5.1"))
import agent_tools  # noqa: E402

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

CLOCK = ("The time now is 22 December 2026, 14:00 UTC. Times from the tools are in UTC: say so. Keep replies short: "
         "this is a chat. Never say a change or a refund is made: an advisor approves it. Reply in the traveler's "
         "language.")
MESSAGES = {"MSG023050": "rebook", "MSG022835": "refund", "MSG022874": "refund"}  # storm week: en, fr, de
REVIEW_MESSAGE = "MSG023490"  # sequential and group chat: a storm-week rebooking (es) whose booking has four options
LANGUAGES = {"en": "English", "es": "Spanish", "fr": "French", "de": "German"}
REPLIES = {  # the traveler's side, in the traveler's language: the last name, then a pick (rebook) or a yes (refund)
    "en": ("My last name is {}.", {"rebook": "The first one, please.", "refund": "Yes, please go ahead."}),
    "fr": ("Mon nom de famille est {}.", {"rebook": "Le premier, s'il vous plaît.", "refund": "Oui, allez-y."}),
    "de": ("Mein Nachname ist {}.", {"rebook": "Den ersten, bitte.", "refund": "Ja, bitte."}),
    "es": ("Mi apellido es {}.", {"rebook": "El primero, por favor.", "refund": "Sí, adelante."}),
}
LOG = {"calls": [], "usage": [], "said": []}
PACE_SECONDS = 7  # at most 9 model calls a minute: our build allowed 10, and the lab's mini allows 50


def count_tokens(agent):
    """Record every model call's usage, per agent (a streamed call reports it when its stream ends)."""
    def record(response):
        u = getattr(response, "usage_details", None) or {}
        LOG["usage"].append({"agent": agent, "input_tokens": u.get("input_token_count") or 0,
                             "output_tokens": u.get("output_token_count") or 0})
        if getattr(response, "text", ""):  # what the agent said (a call that only asks for tools says nothing)
            LOG["said"].append({"author": agent, "text": response.text})
        return response

    @chat_middleware
    async def middleware(context, call_next):
        # retries a rate limit on calls that aren't streamed (sequential, group); a streamed call (handoff) is read
        # after this loop, so an error in mid-stream isn't retried here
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


def booking_tools(api, identity):
    """The booking API's operations as Agent Framework tools; who asks is filled in here, never by the model."""
    schemas = agent_tools.tool_schemas(["get_booking", "get_booking_options", "get_refund_quote",
                                        "request_approval"], api)

    def call(name, **args):
        status, result = agent_tools.call(schemas, name, args, identity, api)
        LOG["calls"].append({"agent": identity, "function": name, "arguments": args, "status": status,
                             "result": result})
        return json.dumps(result)

    @tool(description="A booking's flights, cabin and status; needs the traveler's last name")
    def get_booking(booking_reference: Annotated[str, "The six-character booking reference"],
                    last_name: Annotated[str, "The traveler's last name, as on the booking"]) -> str:
        return call("get_booking", booking_reference=booking_reference, last_name=last_name)

    @tool(description="Up to five alternatives with open seats for the booking's canceled flight")
    def get_booking_options(booking_reference: Annotated[str, "The six-character booking reference"],
                            last_name: Annotated[str, "The traveler's last name, as on the booking"]) -> str:
        return call("get_booking_options", booking_reference=booking_reference, last_name=last_name)

    @tool(description="What a refund for the booking's canceled flights would be, in US dollars, and who approves it")
    def get_refund_quote(booking_reference: Annotated[str, "The six-character booking reference"],
                         last_name: Annotated[str, "The traveler's last name, as on the booking"]) -> str:
        return call("get_refund_quote", booking_reference=booking_reference, last_name=last_name)

    @tool(description="Ask a person to approve a rebooking or a refund; returns a pending approval")
    def request_approval(action: Literal["rebook", "refund"], booking_reference: str,
                         summary: Annotated[str, "What you propose, in one sentence"],
                         amount_usd: Annotated[float, "Amount in US dollars; 0 for a rebooking"]) -> str:
        return call("request_approval", action=action, booking_reference=booking_reference, summary=summary,
                    amount_usd=amount_usd)

    return {"get_booking": get_booking, "get_booking_options": get_booking_options,
            "get_refund_quote": get_refund_quote, "request_approval": request_approval}


def reply_in(language):
    """The language the traveler writes in, from the message itself: the booking's traveler record can name another."""
    name = LANGUAGES[language]
    return f" The traveler writes in {name}: reply only in {name}."


def agents(client, api, language="en"):
    """Triage (no tools), rebooking and refund: each holds only the tools its job needs."""
    rb, rf = booking_tools(api, "rebooking_agent"), booking_tools(api, "refund_agent")
    triage = Agent(client=client, name="triage_agent", middleware=[count_tokens("triage_agent")],
                   require_per_service_call_history_persistence=True,
                   description="Reads the traveler's first message and routes it",
                   instructions="You are Nexa Air's first contact on a disruption day. Read the traveler's message. "
                                "If they want a new flight, hand off to rebooking_agent. If they want their money "
                                "back, hand off to refund_agent. Don't answer booking questions yourself. " + CLOCK
                                + reply_in(language))
    rebooking = Agent(client=client, name="rebooking_agent", middleware=[count_tokens("rebooking_agent")],
                      require_per_service_call_history_persistence=True,
                      description="Finds new flights for a canceled booking and asks for approval",
                      tools=[rb["get_booking"], rb["get_booking_options"], rb["request_approval"]],
                      instructions="You rebook travelers whose flight was canceled. Ask for the booking reference "
                                   "and last name if you don't have both. Offer at most two options from "
                                   "get_booking_options. When the traveler picks one, call request_approval with "
                                   "action rebook. " + CLOCK + reply_in(language))
    refund = Agent(client=client, name="refund_agent", middleware=[count_tokens("refund_agent")],
                   require_per_service_call_history_persistence=True,
                   description="Prepares refunds for canceled flights and asks for approval",
                   tools=[rf["get_booking"], rf["get_refund_quote"], rf["request_approval"]],
                   instructions="You prepare refunds for travelers whose flight was canceled. Ask for the booking "
                                "reference and last name if you don't have both. Get the amount from "
                                "get_refund_quote, tell the traveler, and when they agree, call request_approval "
                                "with action refund and that amount. " + CLOCK + reply_in(language))
    return triage, rebooking, refund


def storm_messages(ids=tuple(MESSAGES)):
    con = connect()
    rows = con.execute(f"""SELECT m.message_id, m.language, m.text, c.started_at, c.pnr, t.last_name
                          FROM messages m JOIN contacts c USING (contact_id) JOIN bookings b ON b.pnr = c.pnr
                          JOIN travelers t USING (traveler_id) WHERE m.message_id IN ({", ".join("?" * len(ids))})""",
                       list(ids)).fetchall()
    found = {r[0]: dict(zip(("message_id", "language", "text", "started_at", "pnr", "last_name"), r)) for r in rows}
    return [{**found[m], "started_at": str(found[m]["started_at"])} for m in ids]


def text_of(messages):
    return [{"author": m.author_name or m.role, "text": m.text} for m in messages if m.text]


async def handoff(client, api):
    """One handoff workflow per message; the traveler's side is played from the data."""
    results = []
    for msg in storm_messages():
        triage, rebooking, refund = agents(client, api, msg["language"])
        workflow = (HandoffBuilder(name="nexa_disruption_desk", participants=[triage, rebooking, refund])
                    .with_start_agent(triage).build())
        name, yes = REPLIES[msg["language"]]
        replies = [name.format(msg["last_name"]), yes[MESSAGES[msg["message_id"]]]]
        start_calls, start_usage = len(LOG["calls"]), len(LOG["usage"])
        transcript, handled_by, pending = [{"author": "traveler", "text": msg["text"]}], [], None
        stream = workflow.run(msg["text"], stream=True)
        while True:
            pending = []
            async for event in stream:
                if event.type == "request_info" and isinstance(event.data, HandoffAgentUserRequest):
                    pending.append(event)
                    said = [t for t in text_of(event.data.agent_response.messages) if t["author"] != "user"]
                    handled_by += [t["author"] for t in said[-1:]]  # the agent now talking to the traveler
                    transcript += [t for t in said if t != transcript[-1]]  # one line per thing said
            if not pending or not replies:
                break
            answer = replies.pop(0)
            transcript.append({"author": "traveler", "text": answer})
            stream = workflow.run(responses={e.request_id: HandoffAgentUserRequest.create_response(answer)
                                             for e in pending}, stream=True)
        results.append({**msg, "handled_by": handled_by, "transcript": transcript,
                        "calls": LOG["calls"][start_calls:], "usage": LOG["usage"][start_usage:]})
        print(f"{msg['message_id']} ({msg['language']}) → {handled_by[-1] if handled_by else '?'}: "
              f"{[c['function'] for c in results[-1]['calls']]}")
    return {"pattern": "handoff", "messages": results}


REVIEW = ("You review a disruption agent's draft reply before a traveler sees it. Check four rules: times are "
          "marked UTC; at most two options; no promise that a change is made or that anyone will contact the "
          "traveler later; every flight comes from the tool results. If all four hold, reply APPROVED and nothing "
          "else. Otherwise list what breaks and write a corrected reply.")


async def sequential(client, api):
    msg = storm_messages((REVIEW_MESSAGE,))[0]
    _, rebooking, _ = agents(client, api, msg["language"])
    reviewer = Agent(client=client, name="reviewer_agent", middleware=[count_tokens("reviewer_agent")],
                     description="Checks a draft reply against the chat rules",
                     instructions=REVIEW + reply_in(msg["language"]))
    task = f"{msg['text']} {REPLIES[msg['language']][0].format(msg['last_name'])}"
    start_calls, start_said = len(LOG["calls"]), len(LOG["said"])
    workflow = SequentialBuilder(participants=[rebooking, reviewer]).build()
    await workflow.run(task)
    conversation = [{"author": "traveler", "text": task}] + LOG["said"][start_said:]
    print(json.dumps(conversation[-2:], indent=1, ensure_ascii=False))
    return {"pattern": "sequential", "task": task, "conversation": conversation, "calls": LOG["calls"][start_calls:],
            "usage": list(LOG["usage"])}


async def group(client, api, max_rounds=4):
    msg = storm_messages((REVIEW_MESSAGE,))[0]
    _, rebooking, _ = agents(client, api, msg["language"])
    reviewer = Agent(client=client, name="reviewer_agent", middleware=[count_tokens("reviewer_agent")],
                     description="Checks a draft reply against the chat rules",
                     instructions=REVIEW + reply_in(msg["language"]))
    task = f"{msg['text']} {REPLIES[msg['language']][0].format(msg['last_name'])}"

    def next_speaker(state):
        return ["rebooking_agent", "reviewer_agent"][state.current_round % 2]

    def approved(conversation):
        last = conversation[-1] if conversation else None  # only the reviewer is told to say APPROVED
        return bool(last and (last.text or "").strip().startswith("APPROVED"))

    workflow = GroupChatBuilder(participants=[rebooking, reviewer], selection_func=next_speaker,
                                termination_condition=approved, max_rounds=max_rounds).build()
    start_calls, start_said = len(LOG["calls"]), len(LOG["said"])
    await workflow.run(task)
    conversation = [{"author": "traveler", "text": task}] + LOG["said"][start_said:]
    turns = conversation[1:]
    print(f"{len(turns)} turns; last: {turns[-1]['author'] if turns else '?'}")
    return {"pattern": "group chat", "task": task, "max_rounds": max_rounds, "conversation": conversation,
            "calls": LOG["calls"][start_calls:], "usage": list(LOG["usage"])}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["show-agents", "handoff", "sequential", "group"])
    ap.add_argument("--api", default=agent_tools.API)
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--save")
    a = ap.parse_args()
    client = FoundryChatClient(project_endpoint=os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "https://unused"),
                               model=a.deployment, credential=DefaultAzureCredential())
    client.client = client.client.with_options(max_retries=10)  # a 429 waits for Retry-After, then retries
    if a.command == "show-agents":
        result = {ag.name: sorted(t.name for t in (ag.default_options.get("tools") or []))
                  for ag in agents(client, a.api)}
        print(json.dumps(result, indent=1))
    else:
        result = asyncio.run({"handoff": handoff, "sequential": sequential, "group": group}[a.command](client, a.api))
        result["model"] = a.deployment
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
