"""Lesson 10.2: turn the pilot's three signals into alert rules, then put one real metric alert on your own resource.

`rules` needs no Azure: it sets each threshold from the pilot's first two weeks (3 to 16 May 2027) and tests it on
the last two:

    python notebooks/lesson_10_2_alerts.py rules

The live steps use the Azure CLI (`az login` first) on your lab's Foundry resource. Set two variables: AZ_RG
(rg-ai103-lab) and AZ_FOUNDRY (the name that setup printed). Lab 10.2 in Resources/ shows how, on Windows, Mac and Linux:

    python notebooks/lesson_10_2_alerts.py metrics                          # requests by status code, last 24 h
    python notebooks/lesson_10_2_alerts.py group --email you@example.com    # who hears, and how
    python notebooks/lesson_10_2_alerts.py create                           # one metric alert: throttled requests
    python notebooks/lesson_10_2_alerts.py show                             # read it back
    python notebooks/lesson_10_2_alerts.py delete                           # the alert, then the group; both gone?

`group` makes an action group, ag-lab-10-2, that emails you. Azure sends a new address a passcode first, and you have 30
minutes to enter it. To use a group that you already have, skip `group` and set AZ_ACTION_GROUP to its name (in the
same resource group): `delete` leaves it alone. A metric alert rule is billed per monitored time series per month,
prorated: delete it the same day. `--save <file>` adds a step's output to a JSON file. With `group`, that includes your
email address, so don't commit it.
"""
import argparse
import importlib.util
import json
import os
import shutil
import statistics as st
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULE = "l10-2-throttled-requests"
METRIC = "AzureOpenAIRequests"          # "Azure OpenAI Requests", split by the StatusCode dimension
THROTTLED_IN_5_MIN = 5                  # more than five 429 responses in five minutes
LAB_GROUP = "ag-lab-10-2"               # the action group `group` makes and `delete` removes
NEEDED = {"rules": (), "metrics": ("AZ_RG", "AZ_FOUNDRY"), "group": ("AZ_RG",), "create": ("AZ_RG", "AZ_FOUNDRY"),
          "show": ("AZ_RG",), "delete": ("AZ_RG",)}


def _monitor():
    p = HERE / "pilot_monitor.py"
    if not p.exists():  # in the public repo both scripts sit side by side in notebooks/
        p = HERE / "lesson_10_2_pilot_monitor.py"
    spec = importlib.util.spec_from_file_location("pilot_monitor", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rules():
    pm = _monitor()
    c = pm.con()
    base = lambda d: d["day"] <= pm.BASELINE_END
    drift = pm.drift_rule(c)
    lat = [d for d in pm.latency(c)["by_day"] if d["deployment"] == "nexa-chat-dzus"]
    p95 = [d["p95_ms"] for d in lat if base(d)]
    tok = [d["tokens_out"] for d in lat if base(d)]
    p95_max = st.mean(p95) + pm.BAND_SD * st.stdev(p95)
    tok_max = st.mean(tok) + pm.BAND_SD * st.stdev(tok)
    lat_fired = [d["day"] for d in lat if not base(d) and d["p95_ms"] > p95_max and d["tokens_out"] <= tok_max]
    sr = pm.safety_rate(c)
    return {"baseline": f"2027-05-03 to {pm.BASELINE_END}", "tested_on": "2027-05-17 to 2027-05-30",
            "groundedness_by_topic": {"rule": f"below the topic's band ({pm.BAND_SD} sd) {pm.RUN_DAYS} days in a row",
                                      "band_low": {t: v["band_low"] for t, v in drift["topics"].items()},
                                      "fired": {t: v["rule_fires"] for t, v in drift["topics"].items() if v["rule_fires"]}},
            "latency_p95_chat": {"rule": "p95 above its band while output tokens a call stay inside theirs",
                                 "p95_ms_max": round(p95_max), "tokens_out_max": round(tok_max, 1), "fired": lat_fired},
            "safety_per_1000": {"rule": "safety events per 1,000 calls above the band", "max": sr["band_high"],
                                "fired": [d for d in sr["days_above_band"] if d > pm.BASELINE_END]}}


def az(*args):
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, *args, "-o", "json"], capture_output=True, text=True)
    if res.returncode:
        sys.exit(f"az {' '.join(args[:4])} failed:\n{res.stderr.strip()}")
    return json.loads(res.stdout) if res.stdout.strip() else None


def resource_id():
    return az("cognitiveservices", "account", "show", "-g", os.environ["AZ_RG"], "-n", os.environ["AZ_FOUNDRY"],
              "--query", "id")


def metrics(hours=24):
    rid = resource_id()
    end = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    m = az("monitor", "metrics", "list", "--resource", rid, "--metric", METRIC, "--aggregation", "Total",
           "--interval", "PT1H", "--filter", "StatusCode eq '*'",
           "--start-time", (end - timedelta(hours=hours)).isoformat(), "--end-time", end.isoformat())
    by_code = {}
    for ts in m["value"][0]["timeseries"]:
        code = next(x["value"] for x in ts["metadatavalues"] if x["name"]["value"].lower() == "statuscode")
        by_code[code] = int(sum(p.get("total") or 0 for p in ts["data"]))
    return {"read_utc": now(), "metric": METRIC, "display_name": m["value"][0]["name"]["localizedValue"],
            "hours": hours, "requests_by_status_code": dict(sorted(by_code.items()))}


def group(email):
    """An action group says who hears, and how: here, one email address."""
    rg = os.environ["AZ_RG"]
    az("monitor", "action-group", "create", "-g", rg, "-n", LAB_GROUP, "--short-name", "lab102",
       "--action", "email", "me", email)
    g = az("monitor", "action-group", "show", "-g", rg, "-n", LAB_GROUP)
    return {"read_utc": now(), "name": g["name"], "enabled": g["enabled"],
            "emails": [r["emailAddress"] for r in g["emailReceivers"]]}


def create():
    rg, rid = os.environ["AZ_RG"], resource_id()
    agid = az("monitor", "action-group", "show", "-g", rg, "-n", os.environ.get("AZ_ACTION_GROUP") or LAB_GROUP,
              "--query", "id")
    az("monitor", "metrics", "alert", "create", "-g", rg, "-n", RULE, "--scopes", rid,
       "--condition", f"total {METRIC} > {THROTTLED_IN_5_MIN} where StatusCode includes 429",
       "--window-size", "5m", "--evaluation-frequency", "1m", "--severity", "3", "--action", agid,
       "--description", "More than five throttled (429) model requests in five minutes")
    return show(created=True)


def show(created=False):
    r = az("monitor", "metrics", "alert", "show", "-g", os.environ["AZ_RG"], "-n", RULE)
    c = r["criteria"]["allOf"][0]
    return {"read_utc": now(), "created": created, "name": r["name"], "enabled": r["enabled"],
            "severity": r["severity"], "evaluation_frequency": r["evaluationFrequency"], "window_size": r["windowSize"],
            "scope": r["scopes"][0].split("/providers/")[-1], "metric": c["metricName"], "aggregation": c["timeAggregation"],
            "operator": c["operator"], "threshold": c["threshold"],
            "dimension": {d["name"]: d["values"] for d in c.get("dimensions", [])},
            "action_group": r["actions"][0]["actionGroupId"].split("/")[-1], "description": r["description"]}


def delete():
    rg = os.environ["AZ_RG"]
    az("monitor", "metrics", "alert", "delete", "-g", rg, "-n", RULE)
    left = az("monitor", "metrics", "alert", "list", "-g", rg, "--query", f"[?name=='{RULE}'].name")
    ours = ("monitor", "action-group", "list", "-g", rg, "--query", f"[?name=='{LAB_GROUP}'].name")
    made = az(*ours)                     # only the group this script made; one you already had stays
    if made:
        az("monitor", "action-group", "delete", "-g", rg, "-n", LAB_GROUP)
        left += az(*ours)
    return {"deleted_utc": now(), "name": RULE, "action_group": LAB_GROUP if made else "none of ours to delete",
            "still_there": bool(left)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=list(NEEDED))
    ap.add_argument("--email", help="group: the address the action group writes to")
    ap.add_argument("--save", help="add the step's output to this JSON file")
    a = ap.parse_args()
    if a.step == "group" and "@" not in (a.email or ""):
        ap.error("group needs --email, the address to write to")
    missing = [k for k in NEEDED[a.step] if not os.environ.get(k)]
    if missing:
        sys.exit(f"set {' and '.join(missing)} first: see the top of this file")
    out = {"rules": rules, "metrics": metrics, "group": lambda: group(a.email), "create": create, "show": show,
           "delete": delete}[a.step]()
    if a.save:
        path = Path(a.save)
        saved = json.loads(path.read_text()) if path.exists() else {}
        saved[a.step] = out
        path.write_text(json.dumps(saved, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
