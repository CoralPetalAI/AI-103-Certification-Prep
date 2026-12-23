"""Your AI-103 lab environment: check your tools, set it up, and clean it up after every lab (Lesson 1.4).

Check your tools, your sign-in and your subscription:
    python labs/lab_env.py check

Create a monthly budget with email alerts, once:
    python labs/lab_env.py budget --amount 50 --email you@example.com

Create the resource group, the Foundry resource, its project and your role:
    python labs/lab_env.py setup

Delete the group and purge Foundry, at the end of every lab:
    python labs/lab_env.py cleanup

Each command runs plain Azure CLI commands (az), signed in as you. The Setup Guide in Resources/ walks you through them.
Keyless by design: the Foundry resource has local (key) authentication switched off, and you reach it with your
Microsoft Entra ID sign-in through the Foundry User role (role ID below; it was called Azure AI User before).
The budget sits on the subscription, so cleanup never removes it.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

LOCATION = "eastus2"                                   # the region every lab in this program is tested in
GROUP = "rg-ai103-lab"
PROJECT = "nexa-air-lab"
FOUNDRY_USER_ROLE = "53ca6127-db72-4b80-b1b0-d745d6d5456d"  # Foundry User (formerly Azure AI User), by ID
TAGS = ["program=AI-103", "purpose=lab"]


def az(*args, check=True):
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, *args, "-o", "json"], capture_output=True, text=True)
    if check and res.returncode:
        sys.exit(f"az {' '.join(args[:3])} failed:\n{res.stderr.strip()}")
    return json.loads(res.stdout) if res.stdout.strip() else None


def account():
    acct = az("account", "show", check=False)
    if not acct:
        sys.exit("Sign in first: az login")
    return acct


def foundry_name(sub_id):
    # One name per subscription, the same every lab, so cleanup and setup always agree. Purge frees it again.
    return "ai103lab-" + hashlib.sha1(sub_id.encode()).hexdigest()[:8]


def check(_):
    for tool, args in (("python", None), ("az", ["version"]), ("azd", ["version"]), ("git", ["--version"])):
        found = shutil.which(tool) if tool != "python" else sys.executable
        print(f"{tool:7} {'ok' if found else 'MISSING'}")
    print(f"python  {sys.version.split()[0]} (this program uses 3.13)")
    acct = account()
    print(f"signed in as {acct['user']['name']}, subscription {acct['name']}")


def budget(a):
    acct = account()
    scope = f"/subscriptions/{acct['id']}"
    start = date.today().replace(day=1).isoformat() + "T00:00:00Z"
    note = {"enabled": True, "operator": "GreaterThanOrEqualTo", "contactEmails": [a.email], "locale": "en-us"}
    body = {"properties": {
        "category": "Cost", "amount": a.amount, "timeGrain": "Monthly",
        "timePeriod": {"startDate": start, "endDate": "2028-12-31T00:00:00Z"},
        "notifications": {
            "Actual_80": {**note, "threshold": 80, "thresholdType": "Actual"},
            "Actual_100": {**note, "threshold": 100, "thresholdType": "Actual"},
            "Forecast_100": {**note, "threshold": 100, "thresholdType": "Forecasted"}}}}
    url = f"https://management.azure.com{scope}/providers/Microsoft.Consumption/budgets/ai103-labs?api-version=2024-08-01"
    with tempfile.TemporaryDirectory() as folder:      # from a file: Windows would break the quotes in the JSON
        request = Path(folder) / "budget.json"
        request.write_text(json.dumps(body), encoding="utf-8")
        out = az("rest", "--method", "put", "--url", url, "--body", f"@{request}")
    spend = out["properties"].get("currentSpend") or {}
    print(f"budget ai103-labs: {a.amount:g} a month, emails at 80% and 100%, plus a 100% forecast")
    print(f"currency: {spend.get('unit') or 'your billing currency'} (a budget uses your account's billing currency)")


def setup(_):
    acct = account()
    name, me = foundry_name(acct["id"]), az("ad", "signed-in-user", "show")["id"]
    az("group", "create", "--name", GROUP, "--location", LOCATION, "--tags", *TAGS)
    az("cognitiveservices", "account", "create", "-g", GROUP, "-n", name, "-l", LOCATION, "--kind", "AIServices",
       "--sku", "S0", "--custom-domain", name, "--assign-identity", "--allow-project-management", "--tags", *TAGS)
    fid = az("cognitiveservices", "account", "show", "-g", GROUP, "-n", name)["id"]
    az("resource", "update", "--ids", fid, "--set", "properties.disableLocalAuth=true")   # keys off: Entra ID only
    az("cognitiveservices", "account", "project", "create", "-g", GROUP, "-n", name, "--project-name", PROJECT,
       "-l", LOCATION)
    az("role", "assignment", "create", "--assignee", me, "--role", FOUNDRY_USER_ROLE, "--scope", fid)
    show = az("cognitiveservices", "account", "show", "-g", GROUP, "-n", name)
    print(json.dumps({"name": show["name"], "endpoint": show["properties"]["endpoint"],
                      "projectEndpoint": f"https://{name}.services.ai.azure.com/api/projects/{PROJECT}",
                      "localAuthDisabled": show["properties"].get("disableLocalAuth"),
                      "state": show["properties"]["provisioningState"]}, indent=2))
    print("Role assignments can take up to five minutes to reach the service.")


def cleanup(_):
    acct = account()
    name = foundry_name(acct["id"])
    # A note on this computer, from the delete to the purge. If you stop cleanup in between, or Azure is slow, the next
    # cleanup still knows that a purge is due. After 48 hours Azure has purged the resource itself.
    note = Path(tempfile.gettempdir()) / f"{name}-to-purge"
    foundry = note.exists() and time.time() - note.stat().st_mtime < 48 * 3600
    if az("group", "exists", "--name", GROUP):
        if any(a["name"] == name for a in az("cognitiveservices", "account", "list", "-g", GROUP) or []):
            foundry = True
            note.touch()
        print(f"deleting {GROUP} and everything in it (a few minutes)")
        az("group", "delete", "--name", GROUP, "--yes")
    # A deleted Foundry resource stays soft-deleted for 48 hours and keeps its name; purge it so the next lab can
    # create it again (purging needs Contributor or Owner on the subscription).
    for _ in range(30 if foundry else 1):               # it can take a few minutes to show up as deleted
        gone = az("cognitiveservices", "account", "list-deleted", check=False) or []
        if any(d["name"] == name for d in gone):
            note.unlink(missing_ok=True)    # Azure lists it now, so the next cleanup finds it without the note
            az("cognitiveservices", "account", "purge", "-g", GROUP, "-n", name, "-l", LOCATION)
            print(f"purged {name}")
            break
        if foundry:
            time.sleep(10)
    else:                                               # no purge happened
        if foundry:
            sys.exit(f"{name} isn't purged yet, because Azure doesn't list it as deleted. "
                     "Run cleanup again in a few minutes.")
    left = az("resource", "list", "--tag", "program=AI-103") or []
    print("nothing left from the labs" if not left else f"still there: {[r['name'] for r in left]}")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").set_defaults(fn=check)
    b = sub.add_parser("budget")
    b.add_argument("--amount", type=float, required=True)
    b.add_argument("--email", required=True)
    b.set_defaults(fn=budget)
    sub.add_parser("setup").set_defaults(fn=setup)
    sub.add_parser("cleanup").set_defaults(fn=cleanup)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
