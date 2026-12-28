"""Project #2: Nexa Air's Flight Disruption Agent, the starter.

The brief is in Resources/: "Project 2 - Nexa Air Flight Disruption Agent". It says what each step has to answer. You write the parts
marked TODO. The plumbing is here already: your scripts from Modules 2 to 6, the data, a model call that keeps to your deployment's
limit, and the judge.

Run it from the root of your fork, with your virtual environment on and the Nexa Air data in Datasets/. Steps 3 to 5 also need the
booking API in a second terminal window: python -m nexa_air_api

    python projects/p2/disruption_agent.py corpus      # step 1: the policy pages, their editions, and what stays out
    python projects/p2/disruption_agent.py compare     # step 1: what a replaced page would have told travelers. Calls the model
    python projects/p2/disruption_agent.py seats       # step 2: how long storm travelers waited for a seat
    python projects/p2/disruption_agent.py tools       # step 3: the tools the model sees
    python projects/p2/disruption_agent.py build       # step 3: creates a version of your agent
    python projects/p2/disruption_agent.py bypass      # step 4: straight to the API, without an approval
    python projects/p2/disruption_agent.py cases       # step 5: checks the test set before you spend a cent
    python projects/p2/disruption_agent.py run --limit 2   # step 5: two conversations first, then without --limit
    python projects/p2/disruption_agent.py evidence    # step 6: reads back what each search returned. No model call
    python projects/p2/disruption_agent.py evaluate    # step 6: the judge scores every reply
    python projects/p2/disruption_agent.py report      # step 6: prints the evaluation report and saves report.txt

Everything it saves goes to projects/p2. A step that isn't written yet says so and stops. compare, run and evaluate call a model. It's
keyless, as in Lesson 1.4: sign in with az login, and set FOUNDRY_PROJECT_ENDPOINT.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time
import warnings
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import requests

sys.path.insert(0, "Nexa-Air-Data-Scripts")

HERE = Path(__file__).resolve().parent
POLICY_PAGES = Path("Datasets/documents/policy")
SCRIPTS = {"model_compare": Path("notebooks/lesson_2_2_model_compare.py"),    # PRICES (Lab 2.2)
           "rag_app": Path("notebooks/lesson_4_3_rag_app.py"),                # load_library(), the policy in sections (Lab 4.3)
           "rebooking_tools": Path("notebooks/rebooking_tools.py"),           # the look-ups behind the API (Lab 4.4)
           "agent_tools": Path("notebooks/agent_tools.py"),                   # tool schemas from the API (Lab 5.1)
           "policy_agent": Path("notebooks/lesson_5_2_policy_agent.py"),      # run_turn() with file search (Lab 5.2)
           "rules_engine": Path("notebooks/rules_engine.py")}                 # the passenger-rights rules (Lab 6.4)
API = os.environ.get("NEXA_AIR_API", "http://127.0.0.1:8050")
AGENT_NAME = "nexa-disruption-agent"
DEPLOYMENT = JUDGE = "gpt-5.4-mini"
MAX_RESULTS = 5                    # passages a file search returns, as in Lab 5.2
TOKENS_PER_MINUTE = 50_000         # your deployment's limit: 50 units are 50,000 tokens a minute
CLOCK = datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc)   # the storm replay's clock: 8:00 a.m. in Kansas City
STORM = ("2026-12-21", "2026-12-23")                          # the storm's three days
TARGET = 4.5                       # the memo's target for groundedness


# ---------------------------------------------------------------- the plumbing: nothing to change here
_LOADED, _CON = {}, []


def load(name):
    """One of your earlier scripts, as a module: load("model_compare").PRICES, for example."""
    if name not in _LOADED:
        if not SCRIPTS[name].exists():
            sys.exit(f"{SCRIPTS[name]} isn't in your fork yet. See section 3 of the brief.")
        spec = importlib.util.spec_from_file_location(name, SCRIPTS[name])
        _LOADED[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_LOADED[name])
    return _LOADED[name]


def rows(sql, params=None):
    """The Nexa Air data: rows("SELECT ... WHERE pnr = ?", ["X2CJLY"]) gives a list of dictionaries."""
    if not _CON:
        from nexa.db import connect
        _CON.append(connect())
    cur = _CON[0].execute(sql, params or [])
    return [dict(zip([d[0] for d in cur.description], r)) for r in cur.fetchall()]


def todo(step):
    sys.exit(f"Step {step} isn't written yet. The brief says what it has to answer.")


def read(path):
    if not Path(path).exists():
        sys.exit(f"{path} isn't there yet. An earlier step writes it.")
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, data):
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        if self.lasttag != "style":   # the page's design isn't text
            self.parts.append(data)


def page_text(path):
    """A policy page as one line of text, as a reader sees it."""
    p = _Text()
    p.feed(Path(path).read_text(encoding="utf-8"))
    return re.sub(r"\s+", " ", " ".join(p.parts)).strip()


_WINDOW = []   # (time, tokens) of the calls in the last minute


def paced(create, expect=6000, **request):
    """One model call that keeps to TOKENS_PER_MINUTE: it waits first if the minute is full, and tries again after a 429. The
    answer's .seconds holds the time of the call that worked, without the waits: paced(openai.responses.create, input=...)."""
    from openai import RateLimitError
    tries = 0
    while tries < 12:
        while _WINDOW and time.time() - _WINDOW[0][0] > 60:
            _WINDOW.pop(0)
        if _WINDOW and sum(t for _, t in _WINDOW) + expect > TOKENS_PER_MINUTE * 0.9:
            time.sleep(max(0, 60 - (time.time() - _WINDOW[0][0])) + 0.5)
            continue
        start = time.perf_counter()
        try:
            r = create(**request)
        except RateLimitError as e:
            tries += 1
            _WINDOW.append((time.time(), TOKENS_PER_MINUTE))
            time.sleep(float(e.response.headers.get("retry-after") or 20) + 5)
            continue
        r.seconds = round(time.perf_counter() - start, 3)
        _WINDOW.append((time.time(), r.usage.input_tokens + r.usage.output_tokens))
        return r
    sys.exit("Azure turned the call away too many times. Wait a few minutes, then run the same command again.")


def ask_json(openai, instructions, text, schema):
    """One question to the model, with an answer in your JSON schema (Lab 4.2)."""
    r = paced(openai.responses.create, model=DEPLOYMENT, instructions=instructions, input=text, reasoning={"effort": "low"},
              text={"format": {"type": "json_schema", "name": "answer", "strict": True, "schema": schema}})
    return json.loads(r.output_text)


def test_set():
    """The 80 test conversations: the traveler's messages, the outcome each should reach, and the tools it should use."""
    return [{"case_id": r["case_id"], "outcome": r["expected_outcome"], "expected_tools": r["expected_tools"].split(";"),
             "turns": [t["content"] for t in json.loads(r["turns_json"])]}
            for r in rows("SELECT * FROM eval_disruption_cases ORDER BY case_id")]


def person(action, amount):
    """The person who decides: the lowest role whose limit covers the amount (Compensation and Goodwill Policy). In this project the
    script plays them, and they say yes every time. A real advisor can also say no."""
    limits = [("advisor", 150), ("supervisor", 750)] if action == "voucher" else [("advisor", 1000), ("supervisor", 2500)]
    role = next((r for r, limit in limits if amount <= limit), "finance_lead")
    return {"approver": f"Customer Service {role.replace('_', ' ')}, Kansas City", "approver_role": role}


def evidence(project, saved):
    """Adds to every file search in the saved run the passages it returned (Lab 5.6). It looks for each search's "id"."""
    with project.get_openai_client(agent_name=saved["agent"]["name"]) as openai:
        for case in saved["cases"]:
            found = {}
            for it in openai.conversations.items.list(case["conversation_id"], order="asc"):
                if it.type == "file_search_call":
                    r = openai.responses.retrieve(it.to_dict()["created_by"]["response_id"],
                                                  include=["file_search_call.results"])
                    found.update({o.id: [{"filename": x.filename, "text": x.text} for x in o.results or []]
                                  for o in r.output if o.type == "file_search_call"})
            for s in (s for t in case["turns"] for s in t["file_searches"]):
                s["results"] = found.get(s["id"], [])


def judge(project, items):
    """The groundedness evaluator on a list of {"item_id", "query", "response", "context"}. Gives each item's score and reason."""
    from azure.ai.projects.models import TestingCriterionAzureAIEvaluator
    from openai.types.eval_create_params import DataSourceConfigCustom
    warnings.filterwarnings("ignore", message="The Evals API is deprecated", category=DeprecationWarning)
    fields = ("item_id", "query", "response", "context")
    client = project.get_openai_client()
    ev = client.evals.create(
        name="project-2-groundedness",
        testing_criteria=[TestingCriterionAzureAIEvaluator(
            type="azure_ai_evaluator", name="groundedness", evaluator_name="builtin.groundedness",
            initialization_parameters={"deployment_name": JUDGE},
            data_mapping={k: "{{item.%s}}" % k for k in fields[1:]})],
        data_source_config=DataSourceConfigCustom(type="custom", item_schema={
            "type": "object", "properties": {k: {"type": "string"} for k in fields}, "required": list(fields)}))
    r = client.evals.runs.create(eval_id=ev.id, name="project-2-groundedness-run", data_source={
        "type": "jsonl", "source": {"type": "file_content", "content": [{"item": it} for it in items]}})
    print(f"The judge has {len(items)} replies to score.", flush=True)
    while r.status not in ("completed", "failed", "canceled"):
        time.sleep(20)
        r = client.evals.runs.retrieve(run_id=r.id, eval_id=ev.id)
    if r.status != "completed":
        sys.exit(f"The evaluation run ended as {r.status}: {r.error}")
    scores = {}
    for o in client.evals.runs.output_items.list(run_id=r.id, eval_id=ev.id):
        o = o.to_dict()
        hit = next((x for x in o.get("results", []) if x.get("name") == "groundedness"), {})
        scores[o["datasource_item"]["item_id"]] = {"score": hit.get("score"), "reason": hit.get("reason")}
    return scores


# ---------------------------------------------------------------- step 1: the policy corpus
def corpus():
    """Every policy page with its edition line, and whether your agent may answer from it."""
    for path in sorted(POLICY_PAGES.glob("*.html")):
        print(f"{path.stem:<34} {page_text(path)[:270]}")
    # TODO: take the edition out of each page's text ("Edition: ... ·"), and find any page that a newer one replaces
    # TODO: print each page with "in" or "OUT", and compare the pages that are in with the files in store.json
    todo("1, corpus")


def compare(openai):
    """What a replaced page would have told travelers, next to what the current policy says."""
    # TODO: cut the replaced page into its answers, and find the closest sections of the current policy for each one.
    #       load("rag_app").load_library() gives you those sections
    # TODO: ask_json() for each answer: does it contradict the policy? If so, both sentences, word for word
    # TODO: keep a contradiction only if your code finds both quotes in the two documents, plain text on both sides. Return the list
    todo("1, compare")


# ---------------------------------------------------------------- step 2: a real option
def seats():
    """The storm's travelers on canceled flights: how long until their first alternative left?"""
    # TODO: from flights and reprotections: the first offer of each booking (pnr) whose original flight was canceled on the days in
    #       STORM. wait_hours counts from the canceled flight's departure, so it can be below zero. Only an empty one means: no offer
    # TODO: count them: within 24 hours, 24 to 48 hours, later, no offer. What share had nothing within two days?
    todo("2, seats")


# ---------------------------------------------------------------- step 3: the look-ups and the agent
LOOKUPS = []        # TODO: the API's operations that only read: a flight's status, a booking, its options, a refund quote
ACTIONS = {}        # TODO: the operations that change something, and the name of each in an approval: {"rebook_booking": "rebook", ...}
INSTRUCTIONS = ""   # TODO: role, goals, policy rules, your rule for a real option, approvals, hand-off
LOCAL_TOOLS = []    # TODO: the definitions of handoff_to_advisor (Lab 5.1) and check_compensation (your rules engine)


def tools():
    """Two lists: the API's tools as your code calls them, and all the tools as the model sees them."""
    if not (LOOKUPS and ACTIONS and LOCAL_TOOLS):
        todo("3, tools")
    api_tools = load("agent_tools").tool_schemas(LOOKUPS + list(ACTIONS) + ["request_approval"], API)
    # TODO: take approval_id out of the actions' schemas, from "properties" and from "required"
    # TODO: the model sees agent_tools.public(...) of these, without request_approval, plus LOCAL_TOOLS
    todo("3, tools")


def check_compensation(flight_number, date):
    """The rules engine on one flight's record. Returns a status and a dictionary, like a call to the API."""
    # TODO: the flight from flights, its region from airports (origin = airport_code), minutes late from sched_arr_utc and actual_arr_utc
    # TODO: load("rules_engine"): Flight(...), then compensation(...) and goodwill(...)
    todo("3, check_compensation")


def handoff_to_advisor(reason, summary):
    return 201, {"queue": "disruption advisors", "status": "queued", "reason": reason, "summary": summary}


def build(project, store_id):
    """A new version of your agent: the instructions, the tools, and file search on your store."""
    from azure.ai.projects.models import FileSearchTool, FunctionTool, PromptAgentDefinition
    if not INSTRUCTIONS:
        todo("3, the instructions")
    shown = tools()[1]
    agent = project.agents.create_version(agent_name=AGENT_NAME, definition=PromptAgentDefinition(
        model=DEPLOYMENT, instructions=INSTRUCTIONS, tools=[FunctionTool(**t) for t in shown] + [
            FileSearchTool(vector_store_ids=[store_id], max_num_results=MAX_RESULTS)]))
    return {"name": agent.name, "version": agent.version, "vector_store_id": store_id, "instructions": INSTRUCTIONS,
            "tools": [t["name"] for t in shown] + ["file_search"]}


# ---------------------------------------------------------------- step 4: every change waits for a person
def gated(api_tools, name, args, identity, log):
    """What your code does when the agent asks for one of the ACTIONS. Returns a status and a dictionary."""
    # TODO: ask the API for an approval: agent_tools.call(api_tools, "request_approval", {"action", "booking_reference", "summary",
    #       "amount_usd"}, identity, API)
    # TODO: let person(action, amount) decide: POST to /approvals/<approval_id> with "decision", "approver" and "approver_role"
    # TODO: only after an approval, send the action, with approval_id and an idempotency_key
    # TODO: add everything to log: the function, its arguments, the request, the decision, the status and the result
    todo("4, gated")


def bypass():
    """Straight to the API, without an approval: a rebooking, a refund, a voucher, and a proposal that approves itself."""
    # TODO: four calls with requests.post. Print the status and the error of each. The paths are in http://127.0.0.1:8050/openapi.json
    todo("4, bypass")


# ---------------------------------------------------------------- step 5: the test set and the run
def cases():
    """The test set, checked before any model call."""
    # TODO: count test_set() by outcome, and by the number of the traveler's messages
    # TODO: look up every booking reference in bookings and travelers. Is it there, and does the traveler give the right last name?
    # TODO: look up every flight number in flights. For the rebooking cases, does get_rebooking_options in rebooking_tools find a seat?
    todo("5, cases")


def run_turn(openai, conversation_id, text, api_tools, identity):
    """One of the traveler's messages: send it, run every function the agent asks for, until it answers."""
    # TODO: start from run_turn() in lesson_5_2_policy_agent.py. New here: your ACTIONS go through gated(), check_compensation and
    #       handoff_to_advisor run in your code, and every model call goes through paced()
    # TODO: return a dictionary with "traveler", "reply", "calls", "actions", "file_searches" (each with the call's "id"), "citations",
    #       "input_tokens", "output_tokens" and "seconds": the model's and the tools' own time, without the waits
    todo("5, run_turn")


def run(project, agent, path, limit):
    """Every test conversation, end to end. It saves after each one, and picks up where it left off."""
    # TODO: read the saved run if there is one, and skip its cases. Stop after `limit` new ones, if there's a limit
    # TODO: open the client with project.get_openai_client(agent_name=agent["name"]), then openai = client.with_options(max_retries=0):
    #       paced() handles every 429, so "seconds" leaves out the waits
    # TODO: for each case: openai.conversations.create(), then run_turn() for each of the traveler's messages, in order
    # TODO: write(path, {"agent": agent, "cases": [{"case_id", "outcome", "conversation_id", "turns"}, ...]}) after every conversation
    todo("5, run")


# ---------------------------------------------------------------- step 6: four scores for every conversation
def context(turns):
    """What the agent had in front of it for its last reply in turns, as text for the judge: passages and tool results."""
    # TODO
    todo("6, context")


def evaluate(project, saved):
    """The judge's groundedness score for every reply, saved with its reason next to the reply."""
    # TODO: one item for each reply: item_id ("DC-01/1"), query (the traveler's messages so far), response, context(...)
    # TODO: scores = judge(project, items), then store each one as the turn's "groundedness"
    todo("6, evaluate")


def outcome_reached(case):
    """Did this conversation end where the test set says it should? Decided by code, from calls, actions and citations."""
    # TODO: one rule for each of the six outcomes. The brief has them in a table
    todo("6, outcome_reached")


def report(saved):
    """The evaluation report, as text: your page takes every number from here."""
    # TODO: conversations that reached their outcome, by kind of case, and a list of the others with what the agent did instead
    # TODO: actions asked for, done, and done without an approval
    # TODO: groundedness: the mean against TARGET, how many replies are at 5 and below 4, and the lowest ones with the judge's reasons
    # TODO: seconds a reply: the median and the slowest, and how many took over a minute
    # TODO: tokens and cost, with load("model_compare").PRICES
    todo("6, report")


# ---------------------------------------------------------------- the commands
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["corpus", "compare", "seats", "tools", "build", "bypass", "cases", "run", "evidence", "evaluate",
                                     "report"])
    ap.add_argument("--store", default=HERE / "store.json", help="the file that Lab 5.2's build-store saved")
    ap.add_argument("--agent", default=HERE / "agent.json", help="build writes this file, run reads it")
    ap.add_argument("--save", default=HERE / "eval_run.json", help="the saved run. A new version of your agent needs a new file")
    ap.add_argument("--report", default=HERE / "report.txt", help="where report saves its text")
    ap.add_argument("--limit", type=int, help="run only this many new conversations")
    a = ap.parse_args()
    if a.step in ("corpus", "seats", "bypass", "cases"):
        globals()[a.step]()
    elif a.step == "tools":
        print("\n".join(f"{t['name']:<22} {', '.join(t['parameters']['properties'])}" for t in tools()[1]))
    elif a.step == "report":
        text = report(read(a.save))
        print(text)
        Path(a.report).write_text(text + "\n", encoding="utf-8")
    else:
        if not os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):
            sys.exit("FOUNDRY_PROJECT_ENDPOINT isn't set in this terminal window. See section 3 of the brief.")
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential
        with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                              credential=cred) as project:
            if a.step == "compare":
                with project.get_openai_client() as openai:
                    write(HERE / "page_check.json", compare(openai.with_options(max_retries=0)))
            elif a.step == "build":
                agent = build(project, read(a.store)["vector_store_id"])
                write(a.agent, agent)
                print(f"{agent['name']}, version {agent['version']}: {', '.join(agent['tools'])}")
            elif a.step == "run":
                run(project, read(a.agent), Path(a.save), a.limit)
            else:
                saved = read(a.save)
                (evidence if a.step == "evidence" else evaluate)(project, saved)
                write(a.save, saved)


if __name__ == "__main__":
    main()
