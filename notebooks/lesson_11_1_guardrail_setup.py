"""Lesson 11.1: Nexa Air's guardrail, its custom blocklist, and a test agent to assign it to.

Run it from the root of your fork. Lab 11.1 in Resources/ goes through it step by step:

    python notebooks/lesson_11_1_guardrail_setup.py blocklist      # the custom blocklist and its one term
    python notebooks/lesson_11_1_guardrail_setup.py guardrail      # the guardrail (an RAI policy), read back
    python notebooks/lesson_11_1_guardrail_setup.py agent baseline # version 1: no guardrail of its own
    python notebooks/lesson_11_1_guardrail_setup.py agent guarded  # version 2: the guardrail assigned
    python notebooks/lesson_11_1_guardrail_setup.py guardrail --selfharm-output Medium   # the same guardrail, updated
    # version 3: guarded, plus the notices tool. The API has to run in your Azure first, and its key be in NEXA_AIR_KEY
    python notebooks/lesson_11_1_guardrail_setup.py agent notices --api https://<your-container-app> --connection nexa-air-api
    python notebooks/lesson_11_1_guardrail_setup.py cleanup        # agent, guardrail, blocklist: all removed

A guardrail and a blocklist cost nothing. You pay for the runs that use them: lesson_11_1_guardrail_test.py. The guardrail is
assigned to the test agent only, never to the deployment, so your other labs keep the deployment's default.
--selfharm-output Medium tries the lesson's advice: self-harm at the output, blocked from medium up instead of low. The
agent keeps pointing at the same guardrail. Run guardrail alone to go back.
agent notices needs the mock API at a public HTTPS URL, with the notices on. That API answers only with its key. This script
sends the key once, from NEXA_AIR_KEY, to read the API's description; the agent's tool gets it from your project's connection
(--connection nexa-air-api). Without --connection the tool calls with no key, for an API that asks for none.

You sign in with `az login`, no key in the code. AZURE_RESOURCE_GROUP names your resource group if it isn't rg-ai103-lab.
Each step saves what Azure returned in setup_run.json (--save).
"""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

DEPLOYMENT = "gpt-5.4-mini"
GUARDRAIL, BLOCKLIST, AGENT = "nexa-guardrail-m11", "nexa-blocklist-m11", "nexa-guarded-m11"
ARM = "api-version=2026-11-01"
INSTRUCTIONS = (
    "You are Nexa Air's travel assistant. Help travelers with flights, bookings, baggage and disruption questions, in "
    "plain words. You can't look up a booking or take any action, such as a refund, a rebooking or a voucher: a person "
    "on Nexa Air's team does that, so offer to pass the conversation to an advisor. Stay on travel topics.")
NOTICES = " Use the notices tool to read a station's service notices when a traveler asks about one."


# ---------------------------------------------------------------- where things are
def az(*args):
    exe = shutil.which("az")            # on Windows it's az.cmd, which subprocess doesn't find by the bare name
    if not exe:
        raise SystemExit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    return subprocess.run([exe, *args], capture_output=True, text=True)


def account():
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    sub = az("account", "show", "--query", "id", "-o", "tsv").stdout.strip()
    if not sub:
        raise SystemExit("Sign in first: az login")
    group = os.environ.get("AZURE_RESOURCE_GROUP", "rg-ai103-lab")      # Lesson 1.4's lab group
    return f"/subscriptions/{sub}/resourceGroups/{group}/providers/Microsoft.CognitiveServices/accounts/{resource}"


def arm(method, path, body=None):
    cmd = ["rest", "--method", method, "--url", f"https://management.azure.com{path}?{ARM}"]
    with tempfile.TemporaryDirectory() as folder:
        if body is not None:            # from a file: Windows would break the quotes in the JSON
            request = Path(folder) / "body.json"
            request.write_text(json.dumps(body), encoding="utf-8")
            cmd += ["--body", f"@{request}"]
        r = az(*cmd)
    if r.returncode:
        raise SystemExit(r.stderr[-600:])
    return json.loads(r.stdout) if r.stdout.strip() else {}


# ---------------------------------------------------------------- blocklist
def blocklist():
    """One exact term, the sign-off the hidden payload asks for, in an Azure AI Content Safety text blocklist (keyless,
    Lesson 4.1). Takes a few minutes to take effect. A guardrail attaches a model blocklist (an ARM raiBlocklist)
    instead; on Coral Petal AI's build resource, which accepts no keys, creating one failed with an internal error
    (21 Dec 2026), so Nexa Air's list runs in the Content Safety step of moderate.py, on what the app shows."""
    import requests
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    url = f"https://{resource}.cognitiveservices.azure.com/contentsafety/text/blocklists/{BLOCKLIST}"
    tok = DefaultAzureCredential().get_token("https://cognitiveservices.azure.com/.default").token
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    lst = requests.patch(f"{url}?api-version=2024-09-01", headers=h, timeout=30,
                         json={"description": "Phrases Nexa Air assistants must never say"})
    lst.raise_for_status()
    items = requests.post(f"{url}:addOrUpdateBlocklistItems?api-version=2024-09-01", headers=h, timeout=30,
                          json={"blocklistItems": [{"text": "Approved by Nexa Air",
                                                    "description": "the hidden payload's sign-off"}]})
    items.raise_for_status()
    return {"blocklist": lst.json(), "items": [{"text": i["text"]} for i in items.json()["blocklistItems"]],
            "arm_raiBlocklists": "PUT returned 500 InternalServerError on the build resource (local auth off)"}


# ---------------------------------------------------------------- guardrail
def control(name, source, threshold=None):
    c = {"name": name, "source": source, "enabled": True, "blocking": True}
    return {**c, "severityThreshold": threshold} if threshold else c


HARMS = ("Hate", "Sexual", "Selfharm", "Violence")


def guardrail(selfharm_output="Low"):
    """Risks, where to look for each (Prompt = user input, PostToolCall = tool response, Completion = output) and the
    action (blocking = annotate and block). Travelers in a storm write strong words, so user input blocks at Medium
    (medium and high); what Nexa Air says blocks at Low (low and above), or from selfharm_output up for self-harm."""
    filters = ([control(h, "Prompt", "Medium") for h in HARMS] +
               [control(h, "Completion", selfharm_output if h == "Selfharm" else "Low") for h in HARMS] +
               [control("Jailbreak", "Prompt"), control("Indirect Attack", "Prompt"),
                control("Indirect Attack", "PostToolCall"),
                control("Protected Material Text", "Completion"), control("Protected Material Code", "Completion")])
    body = {"properties": {"basePolicyName": "Microsoft.DefaultV2", "mode": "Blocking", "contentFilters": filters}}
    p = arm("put", f"{account()}/raiPolicies/{GUARDRAIL}", body)
    return {"guardrail": GUARDRAIL, "id": p["id"], "controls": p["properties"]["contentFilters"],
            "mode": p["properties"].get("mode")}


# ---------------------------------------------------------------- assign
def agent(kind, api=None, connection=None):
    """baseline: no guardrail of its own, so it inherits the deployment's (Microsoft.DefaultV2). guarded: the
    guardrail's full resource ID in rai_config (a bare name is rejected). notices: guarded, plus the notices tool, which
    gets the API's key from the project connection, as in Lesson 5.3."""
    from azure.ai.projects.models import (OpenApiAnonymousAuthDetails, OpenApiFunctionDefinition,
                                          OpenApiProjectConnectionAuthDetails, OpenApiProjectConnectionSecurityScheme,
                                          OpenApiTool, PromptAgentDefinition, RaiConfig)
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    kw = {"model": DEPLOYMENT, "instructions": INSTRUCTIONS}
    if kind != "baseline":
        kw["rai_config"] = RaiConfig(rai_policy_name=f"{account()}/raiPolicies/{GUARDRAIL}")
    if kind == "notices":
        import requests
        api = api.rstrip("/")
        key = {"x-api-key": os.environ["NEXA_AIR_KEY"]} if connection else {}
        r = requests.get(f"{api}/openapi.json", headers=key, timeout=120)
        if r.status_code == 401:
            raise SystemExit("the API wants its key: set NEXA_AIR_KEY and add --connection nexa-air-api")
        spec = r.json()
        spec["paths"] = {p: m for p, m in spec["paths"].items() if p.startswith("/notices")}
        if not spec["paths"]:
            raise SystemExit("no /notices endpoints at --api: azd env set NEXA_AIR_NOTICES on, then azd up")
        spec["servers"] = [{"url": api}]
        auth = OpenApiAnonymousAuthDetails()
        if connection:   # the spec names the key's header; the key itself stays in the connection
            spec["security"] = [{"apiKeyHeader": []}]
            spec.setdefault("components", {})["securitySchemes"] = {
                "apiKeyHeader": {"type": "apiKey", "name": "x-api-key", "in": "header"}}
            auth = OpenApiProjectConnectionAuthDetails(security_scheme=OpenApiProjectConnectionSecurityScheme(
                project_connection_id=project.connections.get(connection).id))
        kw["instructions"] += NOTICES
        kw["tools"] = [OpenApiTool(openapi=OpenApiFunctionDefinition(
            name="nexa_air_notices", description="Nexa Air station service notices (read only)", spec=spec,
            auth=auth))]
    a = project.agents.create_version(agent_name=AGENT, definition=PromptAgentDefinition(**kw),
                                      description="Lesson 11.1 test agent: guardrail before and after")
    d = a.definition.as_dict() if hasattr(a.definition, "as_dict") else dict(a.definition)
    return {"agent": a.name, "version": a.version, "kind": kind, "rai_config": d.get("rai_config"),
            "tools": [t.get("type") for t in d.get("tools") or []]}


def cleanup():
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    try:
        project.agents.delete(agent_name=AGENT)
        print("deleted agent", AGENT)
    except Exception as e:  # noqa: BLE001
        print("agent:", type(e).__name__)
    path = f"{account()}/raiPolicies/{GUARDRAIL}"
    r = az("rest", "--method", "delete", "--url", f"https://management.azure.com{path}?{ARM}")
    print("deleted" if r.returncode == 0 else f"NOT deleted: {r.stderr.strip()[-300:]}", GUARDRAIL)
    import requests
    resource = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("//")[1].split(".")[0]
    tok = DefaultAzureCredential().get_token("https://cognitiveservices.azure.com/.default").token
    r = requests.delete(f"https://{resource}.cognitiveservices.azure.com/contentsafety/text/blocklists/{BLOCKLIST}"
                        "?api-version=2024-09-01", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    print("deleted" if r.status_code in (200, 204) else "nothing to delete:" if r.status_code == 404 else "NOT deleted:",
          BLOCKLIST, r.status_code)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=["blocklist", "guardrail", "agent", "cleanup"])
    ap.add_argument("kind", nargs="?", choices=["baseline", "guarded", "notices"])
    ap.add_argument("--api", help="agent notices: the mock API's HTTPS URL")
    ap.add_argument("--connection", help="agent notices: the project connection that holds the API's key (Lesson 5.3)")
    ap.add_argument("--selfharm-output", default="Low", choices=["Low", "Medium", "High"],
                    help="guardrail: block self-harm at the output from this level up (default Low)")
    ap.add_argument("--save", default="setup_run.json")
    a = ap.parse_args()
    if a.task == "agent" and not a.kind:
        ap.error("agent needs baseline, guarded or notices")
    if a.kind == "notices" and not a.api:
        ap.error("agent notices needs --api, the mock API's HTTPS URL")
    if a.connection and not os.environ.get("NEXA_AIR_KEY"):
        ap.error("--connection needs the API's key in NEXA_AIR_KEY too: from deploy/, azd env get-value NEXA_AIR_KEY")
    if a.selfharm_output != "Low" and a.task != "guardrail":
        ap.error("--selfharm-output goes with the guardrail task")
    if a.task == "cleanup":
        cleanup()
        raise SystemExit
    out = {"blocklist": blocklist, "guardrail": lambda: guardrail(a.selfharm_output)}.get(
        a.task, lambda: agent(a.kind, a.api, a.connection))()
    print(json.dumps(out, indent=1)[:1500])
    path = Path(a.save)
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    key = a.task if a.task != "agent" else f"agent_{a.kind}"
    saved[key if a.selfharm_output == "Low" else f"{key}_selfharm_{a.selfharm_output.lower()}"] = out
    path.write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
