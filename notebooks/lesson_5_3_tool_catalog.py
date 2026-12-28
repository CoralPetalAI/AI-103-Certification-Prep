"""Lesson 5.3: connect agent tools beyond your own function loop: the mock booking API as an OpenAPI tool and as MCP
tools, Content Understanding on a scanned claim form, and a custom Python function.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed, your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1), and the mock booking API running in
another terminal (`python -m nexa_air_api`):

    python notebooks/lesson_5_3_tool_catalog.py openapi --save nexa_air_openapi.json   # local: the trimmed spec
    python notebooks/lesson_5_3_tool_catalog.py mcp-local --save mcp_local.json        # local: list and call
    python notebooks/lesson_5_3_tool_catalog.py service-tools                          # print both tool definitions
    python notebooks/lesson_5_3_tool_catalog.py claim-form --save claim_form.json      # Content Understanding
    python notebooks/lesson_5_3_tool_catalog.py claim-agent --save claim_agent_run.json
    python notebooks/lesson_5_3_tool_catalog.py local-time --store store.json --save local_time_run.json
    python notebooks/lesson_5_3_tool_catalog.py openapi-agent --url <your app's URL> --connection nexa-air-api --save openapi_run.json
    python notebooks/lesson_5_3_tool_catalog.py mcp-agent --url <your app's URL> --connection nexa-air-mcp --save mcp_run.json
    python notebooks/lesson_5_3_tool_catalog.py search-agent --connection <your search connection> --save search_run.json

openapi, mcp-local and service-tools need the API, but no Azure. claim-form reads one scanned claim form with Content
Understanding's prebuilt-layout analyzer, which needs no model deployment (a charge per page). claim-agent and
local-time call gpt-5.4-mini; local-time also needs Lesson 5.2's vector store. The service-side tools (OpenAPI and MCP
on the agent) need an address Foundry can reach: `azd up` in deploy/ puts the API and its MCP server into your Azure
Container Apps. Both answer only with your key, and each tool gets it from a project connection
(deploy/openapi_connection.json and deploy/mcp_connection.json are the templates). search-agent gives an agent Lesson
4.3's index (nexa-policy) as an Azure AI Search tool: it needs that index on your search service, and a project
connection to the service. Each run costs less than a cent on gpt-5.4-mini, plus the search service's hourly charge
while it exists. Keyless (Lesson 4.1), apart from your own API's key. Lab 5.3 in Resources/ walks you through it.
"""
import argparse
import asyncio
import base64
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (AISearchIndexResource, AzureAISearchQueryType, AzureAISearchTool,
                                      AzureAISearchToolResource, FileSearchTool, FunctionTool, MCPTool, MCPToolFilter,
                                      MCPToolRequireApproval, OpenApiFunctionDefinition,
                                      OpenApiProjectConnectionAuthDetails, OpenApiProjectConnectionSecurityScheme,
                                      OpenApiTool, PromptAgentDefinition)
from azure.identity import DefaultAzureCredential

HERE = Path(__file__).resolve().parent
for p in (HERE, HERE.parent / "Lesson 5.1", HERE.parent / "Lesson 5.2"):
    sys.path.insert(0, str(p))
import agent_tools  # noqa: E402

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

READ_ONLY = ["get_flight_status", "find_flights", "get_booking", "get_booking_options"]
MCP_PORT = 8051
CLAIM_FORM = Path("Datasets/documents/claims/PK-006/form.png")   # claim BC26-00037, a scanned form
CU_API = "2025-11-01"


def _load(name, *files):
    path = next(p / f for p in (HERE, HERE.parent / "Lesson 5.2") for f in files if (p / f).exists())
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- APIs as OpenAPI tools
def trimmed_spec(api):
    """The API's OpenAPI description, cut to the read-only operations the agent may call."""
    spec = agent_tools.openapi(api)
    paths = {}
    for path, methods in spec["paths"].items():
        keep = {m: op for m, op in methods.items() if op.get("operationId") in READ_ONLY}
        if keep:
            paths[path] = keep
    return {**spec, "paths": paths, "servers": [{"url": "https://<your-container-app>.azurecontainerapps.io"}]}


def openapi_tool(spec, connection_id="<your OpenAPI project connection's resource ID>"):
    """An OpenAPI tool: the service calls the API itself. Every auth type goes through a project connection."""
    return OpenApiTool(openapi=OpenApiFunctionDefinition(
        name="nexa_air_booking", description="Nexa Air flight status, bookings and rebooking options (read only)",
        spec=spec, auth=OpenApiProjectConnectionAuthDetails(
            security_scheme=OpenApiProjectConnectionSecurityScheme(project_connection_id=connection_id))))


def deployed_spec(spec, url):
    """The saved spec, pointed at your deployed API. It names the key's header; the key itself is in the connection."""
    return {**spec, "servers": [{"url": url}], "security": [{"apiKeyHeader": []}],
            "components": {**spec.get("components", {}), "securitySchemes": {
                "apiKeyHeader": {"type": "apiKey", "name": "x-api-key", "in": "header"}}}}


# ---------------------------------------------------------------- MCP servers
def mcp_tool(url="https://<your-container-app>.azurecontainerapps.io/mcp", connection_id=None):
    """The MCP tool on a Foundry agent: a remote server, the tools it may use, and which calls need approval. A server
    that needs a key gets it from a project connection. Both lists are named: a tool in neither one asks every time."""
    auth = {"project_connection_id": connection_id} if connection_id else {}
    return MCPTool(server_label="nexa_air", server_url=url, allowed_tools=READ_ONLY + ["request_approval"],
                   require_approval=MCPToolRequireApproval(always=MCPToolFilter(tool_names=["request_approval"]),
                                                           never=MCPToolFilter(tool_names=READ_ONLY)),
                   **auth)


# ---------------------------------------------------------------- the calls from the service
SERVICE_INSTRUCTIONS = (
    "You help Nexa Air travelers with flight status and rebooking options. Today is 22 December 2026. Look every fact "
    "up with your tools; never guess. You can't change a booking: if the traveler picks a new flight, call "
    "request_approval once, with amount_usd 0, and say a person decides. Keep replies short: this is a chat.")
STATUS_QUESTION = "Is Nexa Air 297 on 22 December still flying?"
OPTIONS_QUESTION = ("Booking X2CJLY, last name Hill. My flight today was canceled. What is the soonest you can get me "
                    "to Columbus?")
PICK = "I'll take the first one. Please ask for the approval."


def _turn(openai, conversation_id, text, answer_approval=None):
    """One message; the service runs the tools. A pause for approval comes back as an mcp_approval_request: your code
    answers it with an mcp_approval_response, and the service goes on."""
    items, usage, pending = [], [0, 0], text
    while True:
        r = openai.responses.create(conversation=conversation_id, input=pending)
        usage = [usage[0] + r.usage.input_tokens, usage[1] + r.usage.output_tokens]
        out = [json.loads(o.model_dump_json(exclude_none=True)) for o in r.output]
        items += [{**i, "tools": [t["name"] for t in i["tools"]]} if i["type"] == "mcp_list_tools" else i for i in out]
        asked = [i for i in out if i["type"] == "mcp_approval_request"]
        if not asked:
            return {"message": text, "items": items, "reply": r.output_text, "input_tokens": usage[0],
                    "output_tokens": usage[1]}
        pending = [{"type": "mcp_approval_response", "approval_request_id": i["id"], "approve": answer_approval(i)}
                   for i in asked]
        items += pending


async def mcp_local(url):
    """Connect to the MCP server, list its tools, call one."""
    from mcp.client.client import Client
    async with Client(url) as client:
        tools = await client.list_tools()
        result = await client.call_tool("get_flight_status", {"flight_number": 297, "date": "2026-12-22"})
    text = next(c.text for c in result.content if c.type == "text")
    return {"server": url, "tools": [{"name": t.name, "description": t.description,
                                      "parameters": sorted(t.input_schema.get("properties", {}))} for t in tools.tools],
            "call": {"tool": "get_flight_status", "arguments": {"flight_number": 297, "date": "2026-12-22"},
                     "is_error": bool(result.is_error), "result": json.loads(text)}}


# ---------------------------------------------------------------- an index you already run (Lesson 4.3)
SEARCH_QUESTION = "My flight today was canceled. If I don't take either new flight, do I get my money back?"
SEARCH_INSTRUCTIONS = (
    "You answer Nexa Air travelers' policy questions. Search the policy index for every question and answer only "
    "from what it returns; name the policy you used. If the results don't answer the question, say the policy "
    "doesn't say, and offer an advisor. Keep replies short: this is a chat.")


def search_tool(connection_id, index="nexa-policy"):
    """The Azure AI Search tool: an index you already run, through a project connection to its search service.
    Lesson 4.3 embedded the chunks in code and gave the index no vectorizer, so the agent's queries run as keywords
    with the semantic ranker on top."""
    return AzureAISearchTool(azure_ai_search=AzureAISearchToolResource(indexes=[AISearchIndexResource(
        project_connection_id=connection_id, index_name=index, query_type=AzureAISearchQueryType.SEMANTIC, top_k=5)]))


def search_run(openai, question=SEARCH_QUESTION):
    """One question; the service runs the search. Keeps the search call and its output (the chunks it returned),
    and the chunk IDs the reply cites: a marker 【message:n†source】 points at the n-th chunk returned."""
    r = openai.responses.create(input=question, tool_choice="required")
    items = [json.loads(o.model_dump_json()) for o in r.output]
    calls = [i for i in items if i["type"] in ("azure_ai_search_call", "azure_ai_search_call_output")]
    retrieved = [d["id"] for i in calls if i["type"] == "azure_ai_search_call_output"
                 for d in json.loads(i["output"])["documents"]]
    cited = [retrieved[int(n)] for n in dict.fromkeys(re.findall(r"【\d+:(\d+)†", r.output_text))]
    notes = [a for i in items if i["type"] == "message" for c in i["content"] if c["type"] == "output_text"
             for a in c["annotations"]]
    return {"question": question, "search_calls": calls, "retrieved": retrieved, "reply": r.output_text,
            "cited": cited, "citations": notes, "input_tokens": r.usage.input_tokens,
            "output_tokens": r.usage.output_tokens}


# ---------------------------------------------------------------- Content Understanding
def analyze_form(path=CLAIM_FORM, endpoint=None):
    """prebuilt-layout on one scanned form: text and layout, no model deployment needed."""
    endpoint = endpoint or os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/api/projects/")[0]
    token = DefaultAzureCredential().get_token("https://cognitiveservices.azure.com/.default").token
    headers = {"Authorization": f"Bearer {token}"}
    body = {"inputs": [{"data": base64.b64encode(Path(path).read_bytes()).decode(), "mimeType": "image/png"}]}
    r = requests.post(f"{endpoint}/contentunderstanding/analyzers/prebuilt-layout:analyze?api-version={CU_API}",
                      headers=headers, json=body, timeout=60)
    r.raise_for_status()
    while True:
        time.sleep(2)
        g = requests.get(r.headers["Operation-Location"], headers=headers, timeout=30).json()
        if g["status"] in ("Succeeded", "Failed"):
            break
    content = g["result"]["contents"][0]
    return {"analyzer": "prebuilt-layout", "status": g["status"], "file": str(path),
            "markdown": content["markdown"], "pages": len(content.get("pages", [])),
            "lines": [ln["content"] for pg in content.get("pages", []) for ln in pg.get("lines", [])]}


READ_CLAIM_FORM = {"type": "function", "name": "read_claim_form", "strict": True,
                   "description": "Read a baggage claim form with Content Understanding and return its text",
                   "parameters": {"type": "object", "additionalProperties": False, "required": ["claim_number"],
                                  "properties": {"claim_number": {"type": "string",
                                                                  "description": "For example BC26-00037"}}}}
CLAIM_FORMS = {"BC26-00037": CLAIM_FORM}


def read_claim_form(claim_number):
    if claim_number not in CLAIM_FORMS:
        return {"error": f"no scanned form for claim {claim_number}"}
    return {"claim_number": claim_number, "text": analyze_form(CLAIM_FORMS[claim_number])["markdown"]}


# ---------------------------------------------------------------- a custom Python function
LOCAL_TIME = {"type": "function", "name": "local_time", "strict": True,
              "description": "Convert a UTC time from the tools into an airport's local time",
              "parameters": {"type": "object", "additionalProperties": False, "required": ["utc_time", "airport"],
                             "properties": {
                                 "utc_time": {"type": "string", "description": "For example 2026-12-22T21:25Z"},
                                 "airport": {"type": "string", "description": "Airport code, for example RIC"}}}}


def local_time(utc_time, airport):
    """The airport's own time zone comes from the airports table."""
    rows = connect().execute("SELECT time_zone, city FROM airports WHERE airport_code = ?",
                             [airport.upper()]).fetchall()
    if not rows:
        return {"error": f"no Nexa Air airport {airport}"}
    tz, city = rows[0]
    t = datetime.fromisoformat(utc_time.replace("Z", "+00:00")).astimezone(ZoneInfo(tz))
    return {"airport": airport.upper(), "city": city, "time_zone": tz,
            "local_time": t.strftime("%Y-%m-%d %H:%M"), "utc_offset": t.strftime("%z")}


def run_agent(openai, conversation_id, text, local, api_tools, identity, api):
    """One message; function calls run here: our local functions first, the booking API for the rest."""
    calls, rounds, usage, pending = [], 0, [0, 0], text
    while True:
        r = openai.responses.create(conversation=conversation_id, input=pending)
        rounds += 1
        usage[0] += r.usage.input_tokens
        usage[1] += r.usage.output_tokens
        fcs = [o for o in r.output if o.type == "function_call"]
        if not fcs:
            return {"message": text, "calls": calls, "reply": r.output_text, "rounds": rounds,
                    "input_tokens": usage[0], "output_tokens": usage[1]}
        pending = []
        for c in fcs:
            args = json.loads(c.arguments)
            if c.name in local:
                out = local[c.name](**args)
                status, result = out if isinstance(out, tuple) else (200, out)
            else:
                status, result = agent_tools.call(api_tools, c.name, args, identity, api)
            calls.append({"function": c.name, "arguments": args, "status": status, "result": result})
            pending.append({"type": "function_call_output", "call_id": c.call_id, "output": json.dumps(result)})


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["openapi", "mcp-local", "service-tools", "claim-form", "claim-agent",
                                        "local-time", "search-agent", "openapi-agent", "mcp-agent"])
    ap.add_argument("--api", default=agent_tools.API)
    ap.add_argument("--store", default="store.json", help="Lesson 5.2's vector store file")
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--connection", help="the agent commands: your project connection's name")
    ap.add_argument("--url", help="openapi-agent and mcp-agent: your deployed app's URL")
    ap.add_argument("--spec", default="nexa_air_openapi.json", help="openapi-agent: the trimmed spec you saved")
    ap.add_argument("--index", default="nexa-policy", help="search-agent: Lesson 4.3's index")
    ap.add_argument("--agent-name", default="nexa-policy-search", help="search-agent: the agent's name")
    ap.add_argument("--save")
    a = ap.parse_args()
    result = None
    if a.command == "openapi":
        spec = trimmed_spec(a.api)
        ops = [op["operationId"] for m in spec["paths"].values() for op in m.values()]
        print(f"{len(ops)} operations: {', '.join(ops)}")
        result = spec
    elif a.command == "service-tools":
        print(json.dumps(openapi_tool(trimmed_spec(a.api)).as_dict(), indent=1)[:1200] + "\n…")
        print(json.dumps(mcp_tool().as_dict(), indent=1))
    elif a.command == "mcp-local":
        env = {**os.environ, "NEXA_AIR_API": a.api}
        mcp_file = next(p / "nexa_air_mcp.py" for p in (HERE, HERE.parent) if (p / "nexa_air_mcp.py").exists())
        server = subprocess.Popen([sys.executable, str(mcp_file), "--port", str(MCP_PORT),
                                   "--api", a.api], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            time.sleep(4)
            result = asyncio.run(mcp_local(f"http://127.0.0.1:{MCP_PORT}/mcp"))
        finally:
            server.terminate()
        print(f"{len(result['tools'])} tools: {', '.join(t['name'] for t in result['tools'])}")
        print(f"get_flight_status → {json.dumps(result['call']['result'])}")
    elif a.command == "claim-form":
        result = analyze_form()
        print(result["markdown"])
    else:
        with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                              credential=cred) as project:
            if a.command == "search-agent":
                connection = project.connections.get(a.connection)
                agent = project.agents.create_version(agent_name=a.agent_name, definition=PromptAgentDefinition(
                    model=a.deployment, instructions=SEARCH_INSTRUCTIONS, tools=[search_tool(connection.id, a.index)]))
                print(f"agent {agent.name} version {agent.version}")
                with project.get_openai_client(agent_name=agent.name) as client:
                    turn = search_run(client.with_options(max_retries=10))
                print(f"retrieved: {turn['retrieved']}\ncited: {turn['cited']}\n{turn['reply']}")
                result = {"agent": {"name": agent.name, "version": agent.version, "model": a.deployment},
                          "index": a.index, "instructions": SEARCH_INSTRUCTIONS, "turn": turn}
                if a.save:
                    Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n",
                                            encoding="utf-8")
                return
            if a.command in ("openapi-agent", "mcp-agent"):
                url, connection = a.url.rstrip("/"), project.connections.get(a.connection)
                if a.command == "openapi-agent":
                    spec = deployed_spec(json.loads(Path(a.spec).read_text(encoding="utf-8")), url)
                    name, tool, questions = "nexa-flight-status", openapi_tool(spec, connection.id), [STATUS_QUESTION]
                else:
                    name, tool = "nexa-booking-mcp", mcp_tool(f"{url}/mcp", connection.id)
                    questions = [OPTIONS_QUESTION, PICK]
                agent = project.agents.create_version(agent_name=name, definition=PromptAgentDefinition(
                    model=a.deployment, instructions=SERVICE_INSTRUCTIONS, tools=[tool]))
                print(f"agent {agent.name} version {agent.version}")

                def approve(item):  # in the lab, you decide; in an app, the person your code asks
                    print(f"approval asked for: {item['name']} {item['arguments']}")
                    return True
                with project.get_openai_client(agent_name=agent.name) as client:
                    openai = client.with_options(max_retries=5)
                    conv = openai.conversations.create(metadata={"lesson": "5.3"})
                    turns = [_turn(openai, conv.id, q, approve) for q in questions]
                for t in turns:
                    print(f"> {t['message']}\n  {[i['type'] for i in t['items']]}\n{t['reply']}")
                result = {"agent": {"name": agent.name, "version": agent.version, "model": a.deployment},
                          "instructions": SERVICE_INSTRUCTIONS, "turns": turns}
                if a.save:
                    text = json.dumps(result, indent=1, ensure_ascii=False)
                    Path(a.save).write_text(text.replace(url, "https://<your-container-app>.azurecontainerapps.io") + "\n",
                                            encoding="utf-8")
                return
            if a.command == "claim-agent":
                name, tools, local = "nexa-claim-reader", [FunctionTool(**READ_CLAIM_FORM)], {
                    "read_claim_form": read_claim_form}
                instructions = ("You help Nexa Air's baggage claims team read claim forms. Use read_claim_form for "
                                "every claim; the text comes from a scan, so say when a value looks misread. "
                                "Never decide or pay a claim.")
                question = "What kind of claim is BC26-00037, how much is claimed, and is a bag tag given?"
                api_tools, identity = [], "nexa-claim-reader"
            else:
                pa = _load("policy_agent", "policy_agent.py", "lesson_5_2_policy_agent.py")
                store = json.loads(Path(a.store).read_text(encoding="utf-8"))
                api_tools, schemas = pa.agent51.tools(a.api)
                tools = ([FunctionTool(**s) for s in schemas] + [FunctionTool(**LOCAL_TIME)] +
                         [FileSearchTool(vector_store_ids=[store["vector_store_id"]], max_num_results=pa.MAX_RESULTS)])
                name, local = pa.agent51.AGENT_NAME, {"local_time": local_time,
                                                     "handoff_to_advisor": pa.agent51.handoff_to_advisor}
                instructions = pa.INSTRUCTIONS + (" When you give a time, give the local time at that airport "
                                                  "too, from local_time.")
                question = "When does Nexa Air 305 leave Richmond today, in local time?"
            agent = project.agents.create_version(
                agent_name=name, definition=PromptAgentDefinition(model=a.deployment, instructions=instructions,
                                                                  tools=tools))
            identity = f"{agent.name}:{agent.version}" if a.command == "local-time" else identity
            print(f"agent {agent.name} version {agent.version}")
            with project.get_openai_client(agent_name=agent.name) as client:
                openai = client.with_options(max_retries=10)
                conv = openai.conversations.create(metadata={"lesson": "5.3"})
                turn = run_agent(openai, conv.id, question, local, api_tools, identity, a.api)
            print(f"tools: {[c['function'] for c in turn['calls']]}\n{turn['reply']}")
            result = {"agent": {"name": agent.name, "version": agent.version, "model": a.deployment},
                      "instructions": instructions, "turn": turn}
    if a.save and result is not None:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
