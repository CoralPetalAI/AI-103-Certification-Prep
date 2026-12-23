"""Project #1: Nexa Air's Foundry Platform Blueprint, the starter.

The brief is in Resources/: "Project 1 - Nexa Air Foundry Platform Blueprint". It says what each step has to answer. You write the
parts marked TODO. The plumbing is here already: your scripts from Modules 2 and 3, the data, and one call to a model.

Run it from the root of your fork, with your virtual environment on and the Nexa Air data in Datasets/:

    python projects/p1/blueprint.py services     # step 1: the twelve requests: service and model
    python projects/p1/blueprint.py probe --endpoint https://<name>.openai.azure.com/
                                                 # step 2: measures the agent's call. Costs a few cents. Run it once
    python projects/p1/blueprint.py demand       # step 3: conversations month by month
    python projects/p1/blueprint.py cost         # step 3: the monthly bill against the cap
    python projects/p1/blueprint.py sizes        # step 4: units for each zone's busiest hour
    python projects/p1/blueprint.py code         # step 5: writes infra/deployments.json for the Bicep file

A step that isn't written yet says so and stops. Only the probe calls a model. It's keyless, as in Lesson 1.4.
"""
import argparse
import importlib.util
import json
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import certifi

sys.path.insert(0, "Nexa-Air-Data-Scripts")

HERE = Path(__file__).resolve().parent
DOCS = Path("Datasets/documents")
SCRIPTS = {"service_map": Path("notebooks/lesson_2_1_service_map.py"),
           "model_compare": Path("notebooks/lesson_2_2_model_compare.py"),
           "sizing": Path("notebooks/lesson_3_2_deployment_sizing.py")}
PROBE_RUN = HERE / "probe_run.json"  # your probe saves its run here, and the later steps read it

# Your assumptions and your own readings, in one place. Your page names every one of them.
CALLS_PER_CONVERSATION = 3           # an assumption: as in your lab in Lesson 3.2
PROBE_MESSAGES = 10                  # how many travelers' messages the probe sends: 10 to 25 is enough
HOURS_PER_MONTH = 730                # Azure's price pages count a month like this
DEPLOYMENT = None                    # TODO step 2: the model your service map picks for the disruption agent
SEARCH_USD_PER_HOUR = None           # TODO step 3: Azure AI Search, Basic tier, your region, from Azure's price page
QUOTA_UNITS = None                   # TODO step 4: your Data Zone Standard quota for that model, from Lab 3.1

# Python on a Mac can come without any certificates; certifi (in requirements.txt) brings them.
TLS = ssl.create_default_context()
TLS.load_verify_locations(certifi.where())


# ---------------------------------------------------------------- the plumbing: nothing to change here
def load(name):
    """One of your earlier scripts, as a module: load("model_compare").PRICES, for example."""
    spec = importlib.util.spec_from_file_location(name, SCRIPTS[name])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def con():
    """The Nexa Air data: con().sql("SELECT ...").df() gives a table, .fetchall() gives rows."""
    from nexa.db import connect
    return connect()


def todo(step):
    sys.exit(f"Step {step} isn't written yet. The brief says what it has to answer.")


def get_token():
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the Setup Guide (Lesson 1.4).")
    res = subprocess.run([exe, "account", "get-access-token", "--resource", "https://cognitiveservices.azure.com",
                          "--query", "accessToken", "-o", "tsv"], capture_output=True, text=True)
    if res.returncode:
        sys.exit(f"az account get-access-token failed:\n{res.stderr.strip()}")
    return res.stdout.strip()


def ask(endpoint, token, messages, tools):
    """One call to your deployment. Returns the whole answer: its "usage" holds the token counts."""
    body = {"model": DEPLOYMENT, "messages": messages, "tools": tools, "max_completion_tokens": 800}
    req = urllib.request.Request(f"{endpoint.rstrip('/')}/openai/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=90, context=TLS) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 5:  # a lab deployment is small on purpose: wait as asked, then retry
                time.sleep(int(e.headers.get("retry-after") or 20) + 1)
                continue
            sys.exit(f"HTTP {e.code} {e.read().decode()[:300]}")


def tool(name, description, **params):
    """One tool definition: tool("name", "what it does", first_input="what to give it")."""
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in params.items()},
        "required": list(params)}}}


# ---------------------------------------------------------------- step 1: services and models
def services():
    """Prints your service map from Lab 2.1, one line per request."""
    sm = load("service_map")
    for r in sm.service_map(sm.read_catalog(DOCS / "engagement/request-catalog.md")):
        print(f"{r['n']:>2}  {r['service']:<22} {r['pick']}")
    # TODO: count the requests per service, and list the models the platform has to deploy
    todo("1, services")


# ---------------------------------------------------------------- step 2: what one agent call carries
def agent_instructions():
    """Everything the agent is told before a traveler writes."""
    # TODO: the brief in Datasets/documents/engagement/agent-brief-disruption.md, plus one passage of a policy page in
    #       Datasets/documents/policy/ to ground the answer
    todo("2, the instructions")


TOOLS = []  # TODO: one tool(...) for each of the six tools that the agent's brief names


def probe(endpoint):
    """Sends the same first call for a small sample of messages, and saves the usage fields."""
    if DEPLOYMENT is None or not TOOLS:
        todo("2, probe")
    # TODO: take PROBE_MESSAGES messages of US travelers, from web chat and the app. Look at the tables messages and
    #       contacts. Sort them, so that you'd get the same sample again.
    # TODO: call ask() once for each: the instructions as the "system" message, the traveler's text as the "user" message
    # TODO: keep the message's ID, prompt_tokens, completion_tokens and the names of the tools it asked for. No text.
    # TODO: write the run to PROBE_RUN as JSON, and print the averages
    todo("2, probe")


# ---------------------------------------------------------------- step 3: demand and the bill
def demand():
    """Conversations by month, the busiest month, and what the disruption days carry."""
    # TODO: 2026, US web chat and app messaging, month by month, from contact_volume_hourly
    # TODO: the days when more than 8% of departures were canceled at either hub, from flights, and their share of the
    #       year's chat and app contacts
    todo("3, demand")


def cost(calls):
    """The monthly bill at list prices, for an average month and the busiest one, against the cap."""
    # TODO: conversations x calls x the cost of a call, plus the search service. load("model_compare").PRICES holds
    #       US dollars per million tokens, (input, output)
    # TODO: turn it around: how many calls, or tokens, does the cap allow per conversation in the busiest month?
    todo("3, cost")


# ---------------------------------------------------------------- step 4: sizes and quota
def sizes(calls):
    """Units for each zone's busiest hour, by requests and by tokens. The larger one counts."""
    # TODO: load("sizing") has your Lab 3.2 functions: hourly(), profile_by_zone(), needs()
    # TODO: hold the US size against QUOTA_UNITS
    todo("4, sizes")


# ---------------------------------------------------------------- step 5: the sizes, written for the Bicep file
def code(calls):
    """Writes infra/deployments.json: one list per zone, each entry with name, model, version, sku and capacity."""
    # TODO: main.bicep reads this file with loadJsonContent(), so nobody types a capacity by hand
    todo("5, code")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["services", "probe", "demand", "cost", "sizes", "code"])
    ap.add_argument("--endpoint", help="probe: https://<name>.openai.azure.com/, with the name of your Foundry resource")
    ap.add_argument("--calls", type=int, default=CALLS_PER_CONVERSATION, help="model calls per conversation")
    a = ap.parse_args()
    if a.step in ("cost", "sizes", "code") and not PROBE_RUN.exists():
        sys.exit("Run the probe first (step 2): this step needs your saved run.")
    if a.step == "probe":
        if not a.endpoint:
            sys.exit("Give --endpoint https://<name>.openai.azure.com/, with the name of your Foundry resource")
        probe(a.endpoint)
    elif a.step in ("cost", "sizes", "code"):
        {"cost": cost, "sizes": sizes, "code": code}[a.step](a.calls)
    else:
        {"services": services, "demand": demand}[a.step]()


if __name__ == "__main__":
    main()
