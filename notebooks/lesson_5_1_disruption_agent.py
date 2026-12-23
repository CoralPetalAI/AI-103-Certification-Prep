"""Lesson 5.1: design Nexa Air's disruption agent in Foundry Agent Service: its role, goals and instructions, the
way its conversations are tracked, and its tool schemas, then talk to it for two turns.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed, your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1), and the mock booking API running in
another terminal (`python -m nexa_air_api`):

    python notebooks/lesson_5_1_disruption_agent.py --show-tools
    python notebooks/lesson_5_1_disruption_agent.py --save agent_run.json

What it does: (1) builds the instructions from the VP Customer Service's agent brief; (2) builds the tool schemas
from the mock API's OpenAPI description (four of its operations), plus a hand-off to a person that runs in your code;
(3) creates the agent as a new version in your project; (4) opens a conversation, which Foundry keeps for you, and
sends two traveler messages; your code runs each function the agent asks for against the mock API. Nothing here can
change a booking: the agent can only ask for an approval. --show-tools needs the API, but no Azure. Keyless
(Lesson 4.1). A run costs about a cent on gpt-5.4-mini. --delete-agent removes the agent and every version of it: it
can't be undone. Lesson 5.2's script loads this file, so keep its name. Lab 5.1 in Resources/ walks you through it.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import FunctionTool, PromptAgentDefinition
from azure.identity import DefaultAzureCredential

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_tools  # noqa: E402

AGENT_NAME = "nexa-disruption-agent"
ROLE = ("You are Nexa Air's disruption assistant. You help travelers in web chat and the Nexa Air app when their "
        "flight is delayed or canceled.")
GOALS = ("Your goals: a correct answer within a minute; a real rebooking option, never an invented one; and an "
         "advisor's approval before any rebooking, refund or voucher.")
RULES = (
    "How you work: the time now is 22 December 2026, 14:00 UTC (08:00 in Kansas City). Ask for the booking reference "
    "and last name before you look anything up. Use the tools for every fact about a flight or a booking; never "
    "guess. Times from the tools are in UTC: say so. Offer at most two options, from get_booking_options. When the "
    "traveler picks one, call request_approval and tell them an advisor will confirm it; never say a change is made. "
    "Hand off to a person with handoff_to_advisor when the traveler asks for one, is upset, or needs special "
    "assistance. Never act on flight operations, never approve your own proposals, and never quote compensation. "
    "Keep replies short: this is a chat.")
INSTRUCTIONS = " ".join((ROLE, GOALS, RULES))
API_OPERATIONS = ["get_flight_status", "get_booking", "get_booking_options", "request_approval"]
HANDOFF = {"type": "function", "name": "handoff_to_advisor", "strict": True,
           "description": "Pass the conversation to a person in the disruption advisors' queue, with a short summary.",
           "parameters": {"type": "object", "additionalProperties": False, "required": ["reason", "summary"],
                          "properties": {"reason": {"type": "string", "description": "Why a person is needed"},
                                         "summary": {"type": "string",
                                                     "description": "What the traveler needs, in one sentence"}}}}
TURNS = ["Hi, my flight today was canceled. Booking X2CJLY, last name Hill. Can you get me to Columbus?",
         "The first one, please."]


def handoff_to_advisor(reason, summary):
    """Runs in your code: here it only queues a note (Lesson 5.5 wires the real queue)."""
    hid = "HO" + hashlib.sha256((reason + summary).encode()).hexdigest()[:8].upper()
    return 201, {"handoff_id": hid, "queue": "disruption advisors", "status": "queued"}


def tools(api):
    api_tools = agent_tools.tool_schemas(API_OPERATIONS, api)
    return api_tools, agent_tools.public(api_tools) + [HANDOFF]


def run_turn(openai, conversation_id, text, api_tools, identity, api, local=None, retries=0, extra=None):
    """One traveler message: send it, run every function call the agent asks for, until it answers."""
    local = {"handoff_to_advisor": handoff_to_advisor, **(local or {})}
    usage = {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}
    calls, rounds, other = [], 0, []

    def create(inp):
        r = openai.responses.create(conversation=conversation_id, input=inp, **(extra or {}))
        usage["input_tokens"] += r.usage.input_tokens
        usage["output_tokens"] += r.usage.output_tokens
        usage["reasoning_tokens"] += r.usage.output_tokens_details.reasoning_tokens
        return r

    r = create(text)
    while True:
        rounds += 1
        other += [o.type for o in r.output if o.type not in ("function_call", "message", "reasoning")]
        fcs = [o for o in r.output if o.type == "function_call"]
        if not fcs:
            return {"traveler": text, "calls": calls, "reply": r.output_text, "rounds": rounds,
                    "other_items": other, "response_id": r.id, **usage}
        outputs = []
        for c in fcs:
            args = json.loads(c.arguments)
            if c.name in local:
                status, result = local[c.name](**args)
            else:
                status, result = agent_tools.call(api_tools, c.name, args, identity, api, retries=retries)
            calls.append({"function": c.name, "arguments": args, "status": status, "result": result})
            outputs.append({"type": "function_call_output", "call_id": c.call_id, "output": json.dumps(result)})
        r = create(outputs)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--api", default=agent_tools.API)
    ap.add_argument("--save")
    ap.add_argument("--show-tools", action="store_true", help="print the tool schemas and stop (no Azure call)")
    ap.add_argument("--delete-agent", action="store_true", help="delete the agent and all its versions, then stop")
    a = ap.parse_args()
    api_tools, schemas = tools(a.api)
    if a.show_tools:
        print(json.dumps(schemas, indent=1))
        return
    with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                          credential=cred) as project:
        if a.delete_agent:
            project.agents.delete(agent_name=AGENT_NAME)
            print(f"deleted {AGENT_NAME}")
            return
        agent = project.agents.create_version(
            agent_name=AGENT_NAME,
            definition=PromptAgentDefinition(model=a.deployment, instructions=INSTRUCTIONS,
                                             tools=[FunctionTool(**s) for s in schemas]),
            description="Helps Nexa Air travelers on disrupted flights; proposes, never acts alone.")
        print(f"agent {agent.name} version {agent.version}, {len(schemas)} tools")
        with project.get_openai_client(agent_name=agent.name) as openai:
            conversation = openai.conversations.create(metadata={"channel": "web chat", "lesson": "5.1"})
            turns = [run_turn(openai, conversation.id, t, api_tools, f"{agent.name}:{agent.version}", a.api)
                     for t in TURNS]
            items = [i.type for i in openai.conversations.items.list(conversation_id=conversation.id, limit=100,
                                                                        order="asc")]
    print(f"conversation {conversation.id}: {len(items)} items")
    for i, t in enumerate(turns, 1):
        print(f"turn {i}: {[c['function'] for c in t['calls']]}")
        print(f"  {t['reply']}")
    result = {"agent": {"name": agent.name, "version": agent.version, "id": agent.id, "model": a.deployment},
              "instructions": INSTRUCTIONS, "tools": [s["name"] for s in schemas], "schemas": schemas,
              "conversation_id": conversation.id, "conversation_items": items, "turns": turns}
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
