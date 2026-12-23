"""Lesson 3.2: size Nexa Air's model deployments from the 2026 hourly chat and app profile, and read a deployment's settings.

Run it from the root of your fork, after `python generate_data.py` and Lesson 2.2's run:

    python notebooks/lesson_3_2_deployment_sizing.py                  # the hourly profile, and what it needs per minute
    python notebooks/lesson_3_2_deployment_sizing.py --calls 3        # if every conversation made three model calls
    python notebooks/lesson_3_2_deployment_sizing.py --show --name <your Foundry resource> --deployment gpt-5.4-mini
                                                                      # read your deployment's settings (read only)

Tokens per call come from your own Lesson 2.2 run (model_compare_gpt-5.4-mini.json, saved in your fork's root):
the triage call every chat or app conversation starts with. Requests and tokens a minute per unit of capacity come
from your deployment's own rate limits (--show), so the units match your model and deployment type.

Lab 3.2 in Resources/ walks you through it.
--show only reads: `az cognitiveservices account deployment show` costs nothing and changes nothing.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")

STORM_DAYS = ("2026-12-21", "2026-12-22", "2026-12-23")   # the December storm (Lesson 1.5)
ZONE_OF_CENTER = {"US Center Central": "US", "US Center East": "US", "UK Center": "EU"}   # Lesson 3.1
HOURS_2026 = 8760

HOURLY = """
SELECT hour_utc, center, SUM(offered) AS contacts
FROM contact_volume_hourly
WHERE year(hour_utc) = 2026 AND channel IN ('web chat', 'app messaging')
GROUP BY hour_utc, center"""


def hourly(con):
    """2026 chat and app contacts offered, one row per hour and center."""
    return con.sql(HOURLY).df()


def profile(df):
    """Average hour, typical-day peak hour (the median day's busiest hour), the storm's busiest hour and the busiest
    hour of the whole year. Size each deployment for its own zone's busiest hour of the year: check the whole year,
    because the storm's hour isn't always it."""
    hours = df.groupby("hour_utc").contacts.sum()
    day = hours.index.strftime("%Y-%m-%d")
    daily_peak = hours.groupby(day).max()
    storm = hours[day.isin(STORM_DAYS)]
    return {"average": hours.sum() / HOURS_2026, "typical_peak": float(daily_peak.median()),
            "storm_peak": float(storm.max()), "storm_peak_hour": str(storm.idxmax()),
            "year_peak": float(hours.max()), "year_peak_hour": str(hours.idxmax())}


def profile_by_zone(df):
    df = df.assign(zone=df.center.map(ZONE_OF_CENTER))
    return {z: profile(g) for z, g in df.groupby("zone")}


def tokens_per_call(run_file):
    """Average tokens (in + out) of one triage call, from your Lesson 2.2 run."""
    s = json.loads(Path(run_file).read_text(encoding="utf-8"))["summary"]
    return (s["prompt_tokens"] + s["completion_tokens"]) / s["messages"]


def per_unit(show):
    """Requests and tokens a minute that one unit of capacity buys on this deployment (from its rate limits)."""
    cap = show["sku"]["capacity"]
    limits = {r["key"]: r["count"] for r in show["properties"]["rateLimits"]}
    return limits["request"] / cap, limits["token"] / cap


def needs(contacts_per_hour, tokens, calls=1, rpm_per_unit=1.0, tpm_per_unit=1000.0):
    """Requests and tokens a minute for an hour's contacts, and the units of capacity that covers both."""
    rpm = contacts_per_hour * calls / 60
    tpm = rpm * tokens
    return {"rpm": rpm, "tpm": tpm, "units": max(math.ceil(rpm / rpm_per_unit), math.ceil(tpm / tpm_per_unit))}


def show_deployment(group, name, deployment):
    """Read only: a deployment's type, capacity, version, upgrade option, guardrail and rate limits."""
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, "cognitiveservices", "account", "deployment", "show", "-g", group, "-n", name,
                          "--deployment-name", deployment, "-o", "json"], capture_output=True, text=True)
    if res.returncode:
        sys.exit(f"deployment show failed:\n{res.stderr.strip()}")
    d = json.loads(res.stdout)
    p = d["properties"]
    return {"name": d["name"], "sku": d["sku"], "properties": {
        "model": {k: p["model"][k] for k in ("format", "name", "version")},
        "versionUpgradeOption": p.get("versionUpgradeOption"), "raiPolicyName": p.get("raiPolicyName"),
        "rateLimits": [{"key": r["key"], "count": r["count"], "renewalPeriod": r["renewalPeriod"]} for r in p["rateLimits"]]}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, default=Path("model_compare_gpt-5.4-mini.json"), help="your Lesson 2.2 run")
    ap.add_argument("--calls", type=int, default=1, help="model calls per conversation")
    ap.add_argument("--show", action="store_true", help="read your deployment's settings (read only)")
    ap.add_argument("--group", default="rg-ai103-lab")
    ap.add_argument("--name", help="your Foundry resource's name")
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--saved", type=Path, help="a saved --show output instead of calling Azure")
    a = ap.parse_args()
    if not a.run.exists():
        sys.exit(f"{a.run} isn't here: it's the file your Lesson 2.2 run saves. Run Lab 2.2 for the mini first.")
    from nexa.db import connect
    df = hourly(connect())
    p = profile(df)
    print(f"Average hour: {p['average']:,.1f} contacts   typical-day peak: {p['typical_peak']:,.0f} "
          f"({p['typical_peak'] / p['average']:.2f}x)   storm peak: {p['storm_peak']:,.0f} "
          f"({p['storm_peak'] / p['average']:.2f}x, {p['storm_peak_hour'][:16]} UTC)   year's busiest hour: "
          f"{p['year_peak']:,.0f} ({p['year_peak_hour'][:16]} UTC)")
    show = None
    if a.saved:
        show = json.loads(a.saved.read_text(encoding="utf-8"))
    elif a.show:
        if not a.name:
            sys.exit("Give --name, your Foundry resource's name (az cognitiveservices account list -g rg-ai103-lab).")
        show = show_deployment(a.group, a.name, a.deployment)
    if show:
        print(json.dumps(show, indent=1))
    rpu, tpu = per_unit(show) if show else (1.0, 1000.0)
    tok = tokens_per_call(a.run)
    print(f"\n{tok:.1f} tokens per call x {a.calls} call(s) per conversation; one unit = {rpu:g} RPM and {tpu:,.0f} TPM")
    for zone, zp in [("all", p)] + sorted(profile_by_zone(df).items()):
        for k in ("average", "typical_peak", "storm_peak", "year_peak"):
            n = needs(zp[k], tok, a.calls, rpu, tpu)
            print(f"{zone:<4} {k:<13} {zp[k]:>8,.1f}/h  {n['rpm']:>7.1f} RPM  {n['tpm']:>9,.0f} TPM  {n['units']:>4} units")
    if show:
        cap = show["sku"]["capacity"]
        print(f"\nThis deployment: {cap} units = {cap * rpu:g} RPM, {cap * tpu:,.0f} TPM")


if __name__ == "__main__":
    main()
