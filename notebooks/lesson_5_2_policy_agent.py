"""Lesson 5.2: give Nexa Air's disruption agent the policy library (file search over a vector store) next to its
function tools, and see what it remembers within a conversation and what it doesn't across two.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed, your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1), and the mock booking API running in
another terminal (`python -m nexa_air_api`):

    python notebooks/lesson_5_2_policy_agent.py build-store --save store.json
    python notebooks/lesson_5_2_policy_agent.py run --store store.json --save policy_run.json
    python notebooks/lesson_5_2_policy_agent.py delete-store --store store.json
    python notebooks/lesson_5_2_policy_agent.py delete-store --name my_store

build-store writes the eleven current help pages of the policy library as plain text, one Markdown file per page
(the text a reader sees, cut by section as in Lesson 4.3; the 2025 FAQ stays out, as the policy assistant brief
says), and uploads them to one vector store; the service chunks, embeds and indexes them. run creates the next
version of the Lesson 5.1 agent with a file search tool on that store and version two's instructions, then holds a
three-turn chat (booking, a refund question, a choice) and a second chat in a new conversation. Keyless (Lesson
4.1). Cost: about three cents of tokens on gpt-5.4-mini, plus file search's own charges (tool calls, and vector
storage per GB per day): delete the store after the lab. delete-store with --name deletes a store you made in the
portal, and its pages with it. It loads lesson_5_1_disruption_agent.py, agent_tools.py and
lesson_4_3_rag_app.py, and Lesson 5.3's script loads this file, so keep the names. Lab 5.2 in Resources/ walks you
through it.
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import FileSearchTool, FunctionTool, PromptAgentDefinition
from azure.identity import DefaultAzureCredential

HERE = Path(__file__).resolve().parent
for p in (HERE, HERE.parent / "Lesson 5.1", HERE.parent / "Lesson 4.3"):
    sys.path.insert(0, str(p))
import agent_tools  # noqa: E402


def _load(name, *files):
    path = next(p / f for p in map(Path, sys.path[:3]) for f in files if (p / f).exists())
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Lesson 5.1: role, tools, the hand-off. Lesson 4.3: the library, as a reader sees it
agent51 = _load("disruption_agent", "disruption_agent.py", "lesson_5_1_disruption_agent.py")
rag = _load("rag_app", "rag_app.py", "lesson_4_3_rag_app.py")

STORE_NAME = "nexa-policy-library"
MAX_RESULTS = 5  # chunks per search: each one is sent to the model as input tokens
GOALS = ("Your goals: a correct, cited answer within a minute; a real rebooking option, never an invented one; and "
         "an advisor's approval before any rebooking, refund or voucher.")
RULES = (
    "How you work: the time now is 22 December 2026, 14:00 UTC (08:00 in Kansas City). Ask for the booking reference "
    "and last name before you look up a booking. Use the tools for every fact about a flight or a booking; never "
    "guess. Times from the tools are in UTC: say so. Offer at most two options, from get_booking_options. When the "
    "traveler picks one, call request_approval and tell them an advisor will confirm it; never say a change is made. "
    "Hand off to a person with handoff_to_advisor when the traveler asks for one, is upset, or needs special "
    "assistance. Never act on flight operations, never approve your own proposals, and never promise to contact the "
    "traveler later: you have no way to. Keep replies short: this is a chat.")
POLICY_RULES = (
    "Policy questions (refunds, compensation, hotels, meals, bags, rights): answer only from file_search results and "
    "name the policy you used. If the results don't answer the question, say the policy doesn't say, and offer an "
    "advisor. Quote compensation only when the policy says the rules cover the traveler's flight.")
INSTRUCTIONS = " ".join((agent51.ROLE, GOALS, RULES, POLICY_RULES))
CHAT = ["Hi, my flight today was canceled. Booking X2CJLY, last name Hill. Can you get me to Columbus?",
        "If I don't take either flight, do I get my money back?",
        "OK, the second one then."]
NEW_CHAT = ["Hi again. Which flight did I choose?"]


def build_store(openai):
    """The eleven current pages, one Markdown file each, in one vector store."""
    pages = {}
    for c in rag.load_library():
        body = c["content"].split("\n", 1)[1]
        pages.setdefault(c["doc"], [f"# {c['title']}"]).append(f"\n## {c['section']}\n{body}")
    store = openai.vector_stores.create(name=STORE_NAME, metadata={"lesson": "5.2"})
    files = []
    with tempfile.TemporaryDirectory() as tmp:
        for doc, parts in pages.items():
            path = Path(tmp) / f"{doc}.md"
            path.write_text("\n".join(parts) + "\n", encoding="utf-8")
            with path.open("rb") as fh:
                f = openai.vector_stores.files.upload_and_poll(vector_store_id=store.id, file=fh)
            files.append({"filename": path.name, "file_id": f.id, "status": f.status,
                          "characters": len(path.read_text(encoding="utf-8")), "usage_bytes": f.usage_bytes})
    store = openai.vector_stores.retrieve(store.id)
    return {"vector_store_id": store.id, "name": store.name, "status": store.status,
            "file_counts": store.file_counts.model_dump(), "usage_bytes": store.usage_bytes,
            "sections": sum(len(p) - 1 for p in pages.values()), "files": files}


def named_store(openai, name):
    """A store that was made in the portal, found by its name, with the pages in it."""
    hits = [s for s in openai.vector_stores.list(limit=100) if s.name == name]
    if len(hits) != 1:
        raise SystemExit(f"{len(hits)} stores have the name {name}. Copy it from the tab Vector stores in the portal.")
    pages = openai.vector_stores.files.list(vector_store_id=hits[0].id, limit=100)
    return {"vector_store_id": hits[0].id, "name": name, "files": [{"file_id": f.id} for f in pages]}


def run_turn(openai, conversation_id, text, api_tools, identity, api):
    """One traveler message: send it, run each function call the agent asks for, until it answers. File search runs
    in the service: its calls and the citations in the answer are recorded."""
    usage = {"input_tokens": 0, "output_tokens": 0}
    calls, searches, rounds = [], [], 0
    r = None
    pending = text
    while True:
        r = openai.responses.create(conversation=conversation_id, input=pending)
        rounds += 1
        usage["input_tokens"] += r.usage.input_tokens
        usage["output_tokens"] += r.usage.output_tokens
        searches += [{"queries": list(o.queries or []), "status": o.status} for o in r.output
                     if o.type == "file_search_call"]
        fcs = [o for o in r.output if o.type == "function_call"]
        if not fcs:
            break
        pending = []
        for c in fcs:
            args = json.loads(c.arguments)
            if c.name == "handoff_to_advisor":
                status, result = agent51.handoff_to_advisor(**args)
            else:
                status, result = agent_tools.call(api_tools, c.name, args, identity, api)
            calls.append({"function": c.name, "arguments": args, "status": status, "result": result})
            pending.append({"type": "function_call_output", "call_id": c.call_id, "output": json.dumps(result)})
    citations = []
    for o in r.output:
        if o.type == "message":
            for part in o.content:
                for a in getattr(part, "annotations", None) or []:
                    if a.type == "file_citation":
                        citations.append({"file_id": a.file_id, "filename": a.filename})
    return {"traveler": text, "calls": calls, "file_searches": searches, "citations": citations,
            "reply": r.output_text, "rounds": rounds, "response_id": r.id, **usage}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["build-store", "run", "delete-store"])
    ap.add_argument("--store", default="store.json", help="the file build-store saved")
    ap.add_argument("--name", help="delete-store: the name of a store you made in the portal")
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--api", default=agent_tools.API)
    ap.add_argument("--save")
    a = ap.parse_args()
    with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                          credential=cred) as project:
        if a.command == "build-store":
            with project.get_openai_client() as openai:
                result = build_store(openai)
            print(f"vector store {result['name']}: {result['file_counts']['completed']} files, {result['status']}")
        elif a.command == "delete-store":
            with project.get_openai_client() as openai:
                store = named_store(openai, a.name) if a.name else json.loads(Path(a.store).read_text(encoding="utf-8"))
                for f in store["files"]:
                    openai.files.delete(f["file_id"])
                openai.vector_stores.delete(store["vector_store_id"])
            print(f"deleted {store['name']} and its {len(store['files'])} files")
            return
        else:
            store = json.loads(Path(a.store).read_text(encoding="utf-8"))
            api_tools, schemas = agent51.tools(a.api)
            tools = [FunctionTool(**s) for s in schemas] + [FileSearchTool(vector_store_ids=[store["vector_store_id"]],
                                                                           max_num_results=MAX_RESULTS)]
            agent = project.agents.create_version(
                agent_name=agent51.AGENT_NAME,
                definition=PromptAgentDefinition(model=a.deployment, instructions=INSTRUCTIONS, tools=tools),
                description="Helps Nexa Air travelers on disrupted flights; cites the policies; proposes, never acts.")
            identity = f"{agent.name}:{agent.version}"
            print(f"agent {agent.name} version {agent.version}, {len(tools)} tools")
            with project.get_openai_client(agent_name=agent.name) as client:
                openai = client.with_options(max_retries=10)  # a 429 waits for Retry-After, then retries
                chats = []
                for turns in (CHAT, NEW_CHAT):
                    conv = openai.conversations.create(metadata={"channel": "web chat", "lesson": "5.2"})
                    done = [run_turn(openai, conv.id, t, api_tools, identity, a.api) for t in turns]
                    items = [i.type for i in openai.conversations.items.list(conversation_id=conv.id, limit=100,
                                                                                order="asc")]
                    chats.append({"conversation_id": conv.id, "items": items, "turns": done})
            for c in chats:
                for t in c["turns"]:
                    used = [x["function"] for x in t["calls"]] + ["file_search"] * len(t["file_searches"])
                    print(f"> {t['traveler']}\n  tools: {used}\n  {t['reply']}")
            result = {"agent": {"name": agent.name, "version": agent.version, "model": a.deployment},
                      "instructions": INSTRUCTIONS, "tools": [s["name"] for s in schemas] + ["file_search"],
                      "vector_store_id": store["vector_store_id"], "chat": chats[0], "new_chat": chats[1]}
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
