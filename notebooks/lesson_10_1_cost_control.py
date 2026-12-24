"""Lesson 10.1: put a cost control (preview) on your own Foundry resource, read it back, delete it.

A cost control is a budget that Foundry enforces itself: it keeps its own running total and, at its threshold, blocks
the requests it covers. This script puts one on the Foundry RESOURCE, so it covers every project in it. Don't put a
lab's control on a project instead: in this preview a project's control counts chat completions but doesn't block them,
and a project that has one can't be deleted, so your lab's cleanup wouldn't finish.

Sign in with `az login` first, and set two variables: AZ_RG (rg-ai103-lab) and AZ_FOUNDRY (the name that setup printed).
Lab 10.1 in Resources/ shows how, on Windows, Mac and Linux.

    python notebooks/lesson_10_1_cost_control.py create --amount 5          # blocks at 100% of 5 dollars a month
    python notebooks/lesson_10_1_cost_control.py show                       # every control on your resource
    python notebooks/lesson_10_1_cost_control.py delete --name monthly-5-block
    python notebooks/lesson_10_1_cost_control.py create --amount 1 --reset Daily --track-only   # only tracks: needs Application Insights

A change takes up to 15 minutes to count. `create` stops if that name exists: delete it first, or pick another with
--name. A block works without Application Insights. `--track-only` doesn't: select one first, in the Foundry portal
(Manage, Cost, Cost Control, Create: "Usage data"), or Azure refuses the control with a 400. It's also where you SEE the
usage. An alert needs an Azure Event Grid topic: add it there too.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

NEEDED = ("AZ_RG", "AZ_FOUNDRY")
TRACK_ONLY = ("A control with no action only tracks, and that needs Application Insights connected: select one first in the "
              'Foundry portal (Manage, Cost, Cost Control, Create: "Usage data"), or leave out --track-only: a block '
              "works without it.")
API = "2026-11-15-preview"             # cost controls are in preview: check Microsoft Learn for a newer version


def az(*args):
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, *args, "-o", "json"], capture_output=True, text=True)
    if res.returncode:
        if "connect Application Insights" in res.stderr:       # Azure's 400 for a control with no action
            sys.exit(f"Azure refused the control. {TRACK_ONLY}")
        sys.exit(f"az {' '.join(args[:3])} failed:\n{res.stderr.strip()}")
    return json.loads(res.stdout) if res.stdout.strip() else None


def cost_control(amount, reset, block_at):
    """The control's settings. A year from now it ends; block_at=None leaves the action out, so it only tracks."""
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    dates = [t.strftime("%Y-%m-%dT%H:%M:%SZ") for t in (start, start + timedelta(days=365))]
    settings = {
        "category": "Cost",            # US dollars ("Tokens" would count tokens)
        "amount": amount,
        "timeGrain": reset,            # Daily, Weekly or Monthly
        "timePeriod": {"startDate": dates[0], "endDate": dates[1]},
    }
    if block_at:
        block = {"type": "Block", "operator": "GreaterThanOrEqualTo", "threshold": block_at, "thresholdType": "Percentage"}
        settings["providerProperties"] = {"actions": {f"Block_GreaterThanOrEqualTo_{block_at}_Percent": block}}
    return {"properties": settings}


def ready():
    """Your Foundry resource's id, once its last change is finished: two changes at the same time can fail with 409."""
    for _ in range(30):
        account = az("cognitiveservices", "account", "show", "-g", os.environ["AZ_RG"], "-n", os.environ["AZ_FOUNDRY"])
        if account["properties"]["provisioningState"] == "Succeeded":
            return account["id"]
        time.sleep(10)
    sys.exit("Your Foundry resource is still changing: try again in a few minutes.")


def url(name=""):
    return f"https://management.azure.com{ready()}/costControls{'/' + name if name else ''}?api-version={API}"


def controls():
    return az("rest", "--method", "get", "--url", url())["value"]


def exists(name):
    return name.lower() in {c["name"].lower() for c in controls()}


def create(amount, reset, block_at, name):
    if exists(name):                   # Azure would replace it, without a word
        sys.exit(f"{name} already exists on this resource: delete it first, or pick another name with --name")
    if not block_at:
        print(TRACK_ONLY, flush=True)
    with tempfile.TemporaryDirectory() as folder:
        body = Path(folder) / "cost_control.json"              # a file, so no shell has to quote the JSON
        body.write_text(json.dumps(cost_control(amount, reset, block_at)), encoding="utf-8")
        az("rest", "--method", "put", "--url", url(name), "--body", f"@{body}")


def delete(name):
    if not exists(name):               # Azure answers a wrong name as if it had deleted something
        sys.exit(f"there is no control named {name} on this resource: show lists them")
    az("rest", "--method", "delete", "--url", url(name))


def show():
    found = controls()
    for c in found:
        p = c["properties"]
        steps = [("alert", n) for n in (p.get("notifications") or {}).values()]
        steps += [(a["type"], a) for a in ((p.get("providerProperties") or {}).get("actions") or {}).values()]
        num = lambda x: f"{x:,.2f}".removesuffix(".00")
        budget = "$" + num(p["amount"]) if p["category"] == "Cost" else num(p["amount"]) + " tokens"
        at = lambda s: num(s["threshold"]) + ("%" if s["thresholdType"] == "Percentage" else "")
        does = ", ".join(f"{what} at {at(s)}" for what, s in steps) or "no action: tracks only"
        print(f"{c['name']}: {budget} {p['timeGrain']}, {does}")
    if not found:
        print("no cost control on this resource")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["create", "show", "delete"])
    ap.add_argument("--amount", type=float, help="the budget, in US dollars")
    ap.add_argument("--reset", choices=["Daily", "Weekly", "Monthly"], default="Monthly")
    ap.add_argument("--block-at", type=int, default=100, help="block at this percent of the amount (1 to 100)")
    ap.add_argument("--track-only", action="store_true", help="no action: only count the usage (needs Application Insights connected)")
    ap.add_argument("--name", help="default: the reset, the amount and block or watch, such as monthly-5-block")
    a = ap.parse_args()
    if a.step == "create" and not (a.amount and a.amount > 0):
        ap.error("create needs --amount, more than 0")
    if a.step == "delete" and not a.name:
        ap.error("delete needs --name (show lists them)")
    if not 1 <= a.block_at <= 100:
        ap.error("--block-at is a percent, 1 to 100")
    missing = [k for k in NEEDED if not os.environ.get(k)]
    if missing:
        sys.exit(f"set {' and '.join(missing)} first: see the top of this file")
    if a.step == "create":
        amount = int(a.amount) if a.amount.is_integer() else a.amount
        kind = "watch" if a.track_only else "block"
        name = a.name or f"{a.reset}-{amount}-{kind}".lower().replace(".", "_")
        create(amount, a.reset, None if a.track_only else a.block_at, name)
        print(f"created {name}: it counts within 15 minutes")
    elif a.step == "show":
        show()
    else:
        delete(a.name)
        print(f"deleted {a.name}")


if __name__ == "__main__":
    main()
