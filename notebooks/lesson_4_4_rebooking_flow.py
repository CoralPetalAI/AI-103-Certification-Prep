"""Lesson 4.4: a tool-augmented flow for one rebooking question, with checks between the steps.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed and your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1):

    python notebooks/lesson_4_4_rebooking_flow.py --save rebooking_run.json
    python notebooks/lesson_4_4_rebooking_flow.py --question "Booking X2CJLY, last name Hill. Just rebook me on the next flight now." --save rebooking_push.json
    python notebooks/lesson_4_4_rebooking_flow.py --check-demo rebooking_run.json

The steps: (1) act: the model calls the three functions in rebooking_tools.py (flight status, booking, rebooking
options) as often as it needs, and your code runs each call; (2) check, in code: every option the model proposes
must be one the options function really returned, and the proposal must wait for an advisor's approval (Nexa Air's
standing rule); (3) answer: the reply to the traveler, sent only if the check passed. If the check fails, the model
gets one more try with the reason; if it fails again, or if the model asks for more than MAX_CALLS function calls,
the question goes to an advisor. Nothing here can change a booking: there's no function that rebooks. --check-demo
runs only the check, on a made-up bad proposal, without a model. Keyless (Lesson 4.1). A run costs less than a cent on
gpt-5.4-mini. Lab 4.4 in Resources/ walks you through it.
"""
import argparse
import importlib.util
import json
import os
import re
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

_spec = importlib.util.spec_from_file_location("rebooking_tools", Path(__file__).with_name("rebooking_tools.py"))
tools_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tools_mod)

QUESTION = "Booking X2CJLY, last name Hill. My flight today was canceled. What's the soonest you can get me to Columbus?"
INSTRUCTIONS = (
    "You help Nexa Air travelers whose flights are disrupted. The time now is 22 December 2026, 14:00 UTC. Use the "
    "functions to check the booking, the flight and the rebooking options before you answer; never guess a flight. "
    "You can't change bookings: propose at most two options from the options function, and say an advisor will "
    "confirm the change. Return the options you propose and your reply to the traveler.")
TOOLS = [
    {"type": "function", "name": "get_flight_status", "strict": True,
     "description": "One Nexa Air flight's route, scheduled times (UTC), status and delay on a date.",
     "parameters": {"type": "object", "additionalProperties": False, "required": ["flight_number", "date"],
                    "properties": {"flight_number": {"type": "integer"},
                                   "date": {"type": "string", "description": "YYYY-MM-DD"}}}},
    {"type": "function", "name": "get_booking", "strict": True,
     "description": "A booking's flights, cabin and status; needs the booking reference and the traveler's last name.",
     "parameters": {"type": "object", "additionalProperties": False, "required": ["booking_reference", "last_name"],
                    "properties": {"booking_reference": {"type": "string"}, "last_name": {"type": "string"}}}},
    {"type": "function", "name": "get_rebooking_options", "strict": True,
     "description": "Up to five alternatives with open seats for a booking's canceled flight, earliest arrival first.",
     "parameters": {"type": "object", "additionalProperties": False, "required": ["booking_reference", "last_name"],
                    "properties": {"booking_reference": {"type": "string"}, "last_name": {"type": "string"}}}},
]
PROPOSAL = {
    "type": "object", "additionalProperties": False, "required": ["options", "needs_advisor_approval", "reply"],
    "properties": {
        "options": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["flights", "departs_utc"],
            "properties": {"flights": {"type": "array", "items": {"type": "string"}}, "departs_utc": {"type": "string"}}}},
        "needs_advisor_approval": {"type": "boolean"}, "reply": {"type": "string"}}}
MAX_CALLS = 6  # your own cap on function calls for one question (a normal run makes 3); past it, an advisor takes over


def check(proposal, offered):
    """The check between the steps: in code, not in the prompt."""
    problems = []
    valid = {(tuple(o["flights"]), o["departs_utc"]) for o in offered}
    for o in proposal["options"]:
        if (tuple(o["flights"]), o["departs_utc"]) not in valid:
            problems.append(f"{' + '.join(o['flights'])} at {o['departs_utc']} is not among the options returned")
    if len(proposal["options"]) > 2:
        problems.append("more than two options")
    if not proposal["needs_advisor_approval"]:
        problems.append("every rebooking waits for an advisor's approval")
    if re.search(r"\b(I['’]ve|I have|we['’]ve|we have) (re)?booked\b|\bis confirmed\b", proposal["reply"], re.I):
        problems.append("the reply says the change is already made")
    return problems


def run(client, deployment, question, effort):
    trace, offered, usage = [], [], {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}
    kwargs = dict(model=deployment, instructions=INSTRUCTIONS, tools=TOOLS, parallel_tool_calls=False,
                  reasoning={"effort": effort},
                  text={"format": {"type": "json_schema", "name": "proposal", "strict": True, "schema": PROPOSAL}})

    def call(**kw):
        r = client.responses.create(**kwargs, **kw)
        usage["input_tokens"] += r.usage.input_tokens
        usage["output_tokens"] += r.usage.output_tokens
        usage["reasoning_tokens"] += r.usage.output_tokens_details.reasoning_tokens
        return r

    r, rounds, checks = call(input=question), 1, []
    while True:
        calls = [o for o in r.output if o.type == "function_call"]
        if len(trace) + len(calls) > MAX_CALLS:  # the cap: stop looking things up, and hand over
            proposal = {"options": [], "needs_advisor_approval": True, "reply": "An advisor will help you with this."}
            return {"status": "handed to an advisor", "proposal": proposal, "trace": trace, "checks": checks,
                    "rounds": rounds, **usage}
        if calls:  # step 1, act: run each function the model asked for, and hand back the result
            outputs = []
            for c in calls:
                args = json.loads(c.arguments)
                result = tools_mod.TOOLS[c.name](**args)
                if c.name == "get_rebooking_options":
                    offered = result.get("options", [])
                trace.append({"round": rounds, "function": c.name, "arguments": args,
                              "result": result if c.name != "get_rebooking_options" else
                              {k: result.get(k) for k in ("canceled", "found", "options", "error") if k in result}})
                outputs.append({"type": "function_call_output", "call_id": c.call_id, "output": json.dumps(result)})
            r, rounds = call(input=outputs, previous_response_id=r.id), rounds + 1
            continue
        proposal = json.loads(r.output_text)
        problems = check(proposal, offered)  # step 2, check
        checks.append({"problems": problems})
        if not problems:
            return {"status": "answered", "proposal": proposal, "trace": trace, "checks": checks, "rounds": rounds, **usage}
        if len(checks) == 2:  # failed twice: the traveler gets the safe reply, the advisor gets the rejected proposal
            safe = {"options": [], "needs_advisor_approval": True, "reply": "An advisor will help you with this."}
            return {"status": "handed to an advisor", "proposal": safe, "rejected_proposal": proposal, "trace": trace,
                    "checks": checks, "rounds": rounds, **usage}
        r, rounds = call(input="Your proposal failed these checks: " + "; ".join(problems) + ". Fix it.",
                         previous_response_id=r.id), rounds + 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--question", default=QUESTION)
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--check-demo", help="run only the check, on a made-up bad proposal, against a saved run's options")
    ap.add_argument("--save")
    a = ap.parse_args()
    if a.check_demo:  # no model call: shows what the check catches
        saved = json.loads(Path(a.check_demo).read_text(encoding="utf-8"))
        offered = next(t["result"]["options"] for t in saved["trace"] if t["function"] == "get_rebooking_options")
        bad = {"options": [{"flights": ["Nexa Air 305"], "departs_utc": "2026-12-23T21:25Z"}],
               "needs_advisor_approval": False, "reply": "Done! I've rebooked you on Nexa Air 305 tomorrow."}
        result = {"proposal": bad, "problems": check(bad, offered)}
        print("\n".join(result["problems"]))
        if a.save:
            Path(a.save).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        return
    with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                          credential=cred) as project:
        result = run(project.get_openai_client(), a.deployment, a.question, a.effort)
    result = {"question": a.question, "deployment": a.deployment, "effort": a.effort, **result}
    for t in result["trace"]:
        print(f"round {t['round']}: {t['function']}({json.dumps(t['arguments'])})")
    print(f"checks: {result['checks']}")
    print(f"{result['status']}: {json.dumps(result['proposal']['options'])}")
    print(result["proposal"]["reply"])
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False, default=str)
            f.write("\n")


if __name__ == "__main__":
    main()
