"""Lesson 10.1: measure the May pilot's throttling and its cost footprint from the call log.

Run it from the root of your fork, after `python generate_data.py`. Lab 10.1 in Resources/ goes through it step by
step:

    python notebooks/lesson_10_1_pilot_calls.py load
    python notebooks/lesson_10_1_pilot_calls.py by_day
    python notebooks/lesson_10_1_pilot_calls.py peak_hours
    python notebooks/lesson_10_1_pilot_calls.py per_minute
    python notebooks/lesson_10_1_pilot_calls.py needed
    python notebooks/lesson_10_1_pilot_calls.py per_conversation
    python notebooks/lesson_10_1_pilot_calls.py cost
    python notebooks/lesson_10_1_pilot_calls.py rollout

pilot_calls has one row per model call of the pilot (3 to 30 May 2027, US web chat): its conversation, the
deployment it called, when (UTC), tokens in and out, latency and the HTTP status. The pilot served US travelers, so
days and hours are read in US Central time; the timestamps stay in UTC, and the conversion is written out in each
query, so every laptop prints the same numbers whatever its own time zone. No Azure call here: this script only reads
the generated data, so it costs nothing.

The demand, sizing and cost figures of your Project #1 blueprint come in as the constants below (your blueprint's
outputs: demand, sizes and cost). The prices are Lesson 2.2's list prices: check your own price sheet.
"""
import argparse
import json
import math
import sys

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

CENTRAL = "(ts_utc AT TIME ZONE 'America/Chicago')"  # a UTC instant read on a Central clock
STORM_DAY = "2027-05-18"

# Lesson 2.2's list prices, US dollars per million tokens (input, output), East US 2, Data Zone Standard, read
# 18 Dec 2026. The call log names deployments, not models: your Project #1 blueprint put the agent on the mini, so
# both deployments are priced as gpt-5.4-mini. Change a row if one of yours runs another model.
PRICES = {"gpt-5.4": (2.75, 16.50), "gpt-5.4-mini": (0.825, 4.95)}
DEPLOYMENT_MODEL = {"nexa-chat-dzus": "gpt-5.4-mini", "nexa-mini-dzus": "gpt-5.4-mini"}

# Your Project #1 blueprint (outputs: demand, sizes, cost)
BLUEPRINT = {"calls_per_conversation": 3, "tokens_per_call": 882,          # the probe's first call, three a conversation
             "us_peak_hour_conversations": 2783, "us_rpm": 139.2, "us_tpm": 122744,
             "average_month_conversations": 291908, "busiest_month_conversations": 421833,
             "cost_per_1000_conversations": 2.72, "search_month_usd": 73.73, "cap_usd": 30000}


def con():
    c = connect()
    c.execute("SET TimeZone='UTC'")  # connect() already does; said again because every date below depends on it
    return c


def rows(c, sql):
    return [dict(zip([d[0] for d in c.description], r)) for r in c.execute(sql).fetchall()]


# ---------------------------------------------------------------- load
def load(c):
    out = rows(c, f"""SELECT COUNT(*) AS calls, COUNT(DISTINCT conversation_id) AS conversations,
                             MIN({CENTRAL})::DATE AS first_day, MAX({CENTRAL})::DATE AS last_day
                      FROM pilot_calls""")[0]
    out["deployments"] = {r["deployment"]: r["calls"] for r in rows(c, """
        SELECT deployment, COUNT(*) AS calls FROM pilot_calls GROUP BY deployment ORDER BY deployment""")}
    out["columns"] = [r["column_name"] for r in rows(c, "DESCRIBE pilot_calls")]
    return out


# ---------------------------------------------------------------- by_day
def by_day(c):
    return rows(c, f"""SELECT {CENTRAL}::DATE AS day, COUNT(*) AS calls,
                              SUM((http_status = 429)::INT) AS throttled
                       FROM pilot_calls GROUP BY day ORDER BY day""")


# ---------------------------------------------------------------- peak_hours
def peak_hours(c):
    hours = rows(c, f"""SELECT HOUR({CENTRAL}) AS hour, COUNT(*) AS calls, SUM((http_status = 429)::INT) AS throttled,
                               SUM((http_status = 429 AND deployment = 'nexa-chat-dzus')::INT) AS throttled_chat,
                               SUM((http_status = 429 AND deployment = 'nexa-mini-dzus')::INT) AS throttled_mini
                        FROM pilot_calls WHERE {CENTRAL}::DATE = '{STORM_DAY}' GROUP BY hour ORDER BY hour""")
    peak = [h for h in hours if h["throttled"] > 0]
    calls, throttled = sum(h["calls"] for h in peak), sum(h["throttled"] for h in peak)
    other = rows(c, f"""SELECT COUNT(*) AS calls, SUM((http_status = 429)::INT) AS throttled
                        FROM pilot_calls WHERE {CENTRAL}::DATE <> '{STORM_DAY}'""")[0]
    return {"hours": hours, "peak_first_hour": peak[0]["hour"], "peak_last_hour": peak[-1]["hour"],
            "peak_calls": calls, "peak_throttled": throttled, "peak_rate": throttled / calls,
            "peak_throttled_chat": sum(h["throttled_chat"] for h in peak),
            "peak_throttled_mini": sum(h["throttled_mini"] for h in peak),
            "other_days_calls": other["calls"], "other_days_throttled": other["throttled"],
            "other_days_rate": other["throttled"] / other["calls"]}


# ---------------------------------------------------------------- per_minute
def per_minute(c, first_hour=15, last_hour=17):
    """The storm afternoon minute by minute, per deployment, against the busiest minute of every other day."""
    minutes = rows(c, f"""SELECT deployment, DATE_TRUNC('minute', {CENTRAL}) AS minute, COUNT(*) AS requests,
                                 SUM(tokens_in + tokens_out) AS tokens, SUM((http_status = 429)::INT) AS throttled
                          FROM pilot_calls
                          WHERE {CENTRAL}::DATE = '{STORM_DAY}' AND HOUR({CENTRAL}) BETWEEN {first_hour} AND {last_hour}
                          GROUP BY ALL ORDER BY deployment, minute""")
    ordinary = {r["deployment"]: r for r in rows(c, f"""
        SELECT deployment, MAX(requests) AS max_requests, MAX(tokens) AS max_tokens FROM (
            SELECT deployment, DATE_TRUNC('minute', {CENTRAL}) AS minute, COUNT(*) AS requests,
                   SUM(tokens_in + tokens_out) AS tokens
            FROM pilot_calls WHERE {CENTRAL}::DATE <> '{STORM_DAY}' GROUP BY ALL) GROUP BY deployment""")}
    out = {}
    for dep in sorted(ordinary):
        ms = [m for m in minutes if m["deployment"] == dep]
        busy = sorted(ms, key=lambda m: m["requests"])[len(ms) // 2:]  # the busier half of the afternoon's minutes
        out[dep] = {"minutes": len(ms), "max_requests": max(m["requests"] for m in ms),
                    "max_tokens": max(m["tokens"] for m in ms),
                    "ordinary_max_requests": ordinary[dep]["max_requests"],
                    "ordinary_max_tokens": ordinary[dep]["max_tokens"],
                    "minutes_above_ordinary_max": sum(m["requests"] > ordinary[dep]["max_requests"] for m in ms),
                    "throttled": sum(m["throttled"] for m in ms),
                    "busy_half_rate": sum(m["throttled"] for m in busy) / sum(m["requests"] for m in busy),
                    "quiet_half_rate": (sum(m["throttled"] for m in ms) - sum(m["throttled"] for m in busy))
                                       / (sum(m["requests"] for m in ms) - sum(m["requests"] for m in busy))}
    return {"by_deployment": out, "minutes": minutes}


# ---------------------------------------------------------------- per_conversation
def per_conversation(c):
    r = rows(c, """SELECT COUNT(DISTINCT conversation_id) AS conversations, COUNT(*) AS calls,
                          SUM(tokens_in) AS tokens_in, SUM(tokens_out) AS tokens_out FROM pilot_calls""")[0]
    n = r["conversations"]
    return {"conversations": n, "calls_per_conversation": r["calls"] / n,
            "tokens_per_conversation": (r["tokens_in"] + r["tokens_out"]) / n,
            "tokens_in_per_conversation": r["tokens_in"] / n, "tokens_out_per_conversation": r["tokens_out"] / n,
            "blueprint_tokens_per_conversation": BLUEPRINT["calls_per_conversation"] * BLUEPRINT["tokens_per_call"]}


# ---------------------------------------------------------------- needed
def needed(c):
    """The storm hour at full US rollout, with the pilot's measured calls and tokens a conversation."""
    p = per_conversation(c)
    peak = BLUEPRINT["us_peak_hour_conversations"]
    rpm, tpm = peak * p["calls_per_conversation"] / 60, peak * p["tokens_per_conversation"] / 60
    return {"peak_hour_conversations": peak, "rpm": rpm, "tpm": tpm,
            "blueprint_rpm": BLUEPRINT["us_rpm"], "blueprint_tpm": BLUEPRINT["us_tpm"],
            "rpm_ratio": rpm / BLUEPRINT["us_rpm"], "tpm_ratio": tpm / BLUEPRINT["us_tpm"]}


# ---------------------------------------------------------------- cost
def cost(c, deployment_model=DEPLOYMENT_MODEL):
    by_dep = rows(c, """SELECT deployment, SUM(tokens_in) AS tokens_in, SUM(tokens_out) AS tokens_out
                        FROM pilot_calls GROUP BY deployment ORDER BY deployment""")
    conversations = per_conversation(c)["conversations"]
    out = {"deployments": {}}
    for r in by_dep:
        pin, pout = PRICES[deployment_model[r["deployment"]]]
        usd = (r["tokens_in"] * pin + r["tokens_out"] * pout) / 1e6
        out["deployments"][r["deployment"]] = {"model": deployment_model[r["deployment"]], "usd": usd}
    out["pilot_usd"] = sum(d["usd"] for d in out["deployments"].values())
    out["per_1000_conversations"] = out["pilot_usd"] / conversations * 1000
    out["blueprint_per_1000"] = BLUEPRINT["cost_per_1000_conversations"]
    out["over_blueprint"] = out["per_1000_conversations"] / BLUEPRINT["cost_per_1000_conversations"]
    return out


# ---------------------------------------------------------------- rollout
def rollout(c, deployment_model=DEPLOYMENT_MODEL):
    per_conv = cost(c, deployment_model)["per_1000_conversations"] / 1000
    month = lambda n: n * per_conv + BLUEPRINT["search_month_usd"]  # plus the search service, used or not
    avg, busiest = month(BLUEPRINT["average_month_conversations"]), month(BLUEPRINT["busiest_month_conversations"])
    return {"average_month_usd": avg, "busiest_month_usd": busiest, "cap_usd": BLUEPRINT["cap_usd"],
            "busiest_share_of_cap": busiest / BLUEPRINT["cap_usd"]}


def show(step, out):
    if step == "load":
        print(f"{out['calls']:,} calls in {out['conversations']:,} conversations, {out['first_day']} to {out['last_day']}")
        print("by deployment:", ", ".join(f"{k} {v:,}" for k, v in out["deployments"].items()))
        print("columns:", ", ".join(out["columns"]))
    elif step == "by_day":
        for d in out:
            print(f"{d['day']}  {d['calls']:>6,} calls  {d['throttled']:>4} throttled")
    elif step == "peak_hours":
        for h in out["hours"]:
            print(f"{h['hour']:02d}:00  {h['calls']:>5,} calls  {h['throttled']:>3} throttled")
        print(f"{out['peak_first_hour']}:00 to {out['peak_last_hour'] + 1}:00 Central: {out['peak_throttled']} of "
              f"{out['peak_calls']:,} calls throttled ({out['peak_rate']:.2%}); chat {out['peak_throttled_chat']}, "
              f"mini {out['peak_throttled_mini']}")
        print(f"every other day: {out['other_days_throttled']} of {out['other_days_calls']:,} ({out['other_days_rate']:.2%})")
    elif step == "per_minute":
        for dep, d in out["by_deployment"].items():
            print(f"{dep}: busiest minute {d['max_requests']} requests, {d['max_tokens']:,} tokens; busiest minute "
                  f"of any other day {d['ordinary_max_requests']} requests, {d['ordinary_max_tokens']:,} tokens")
            print(f"  {d['minutes_above_ordinary_max']} of {d['minutes']} minutes above that; throttled "
                  f"{d['busy_half_rate']:.1%} in the busier half of the minutes, {d['quiet_half_rate']:.1%} in the quieter half")
    elif step == "needed":
        print(f"the storm hour at full US rollout, {out['peak_hour_conversations']:,} conversations: "
              f"{out['rpm']:,.0f} requests and {out['tpm']:,.0f} tokens a minute")
        print(f"the blueprint sized {out['blueprint_rpm']:,.0f} and {out['blueprint_tpm']:,}: "
              f"{out['rpm_ratio']:.1f} and {out['tpm_ratio']:.1f} times as much")
    elif step == "per_conversation":
        print(f"{out['calls_per_conversation']:.1f} calls and {out['tokens_per_conversation']:,.0f} tokens a conversation "
              f"({out['tokens_in_per_conversation']:,.0f} in, {out['tokens_out_per_conversation']:,.0f} out); "
              f"the blueprint planned {out['blueprint_tokens_per_conversation']:,}")
    elif step == "cost":
        for dep, d in out["deployments"].items():
            print(f"{dep} ({d['model']}): ${d['usd']:,.2f}")
        print(f"the pilot: ${out['pilot_usd']:,.2f}; ${out['per_1000_conversations']:.2f} a thousand conversations, "
              f"{out['over_blueprint']:.1f} times the blueprint's ${out['blueprint_per_1000']:.2f}")
    elif step == "rollout":
        print(f"full US rollout: average month ${out['average_month_usd']:,.0f}, busiest month "
              f"${out['busiest_month_usd']:,.0f}: {out['busiest_share_of_cap']:.0%} of the ${out['cap_usd']:,} cap")


STEPS = {"load": load, "by_day": by_day, "peak_hours": peak_hours, "per_minute": per_minute, "needed": needed,
         "per_conversation": per_conversation, "cost": cost, "rollout": rollout}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=list(STEPS))
    ap.add_argument("--json", action="store_true", help="print the result as JSON (chart data)")
    a = ap.parse_args()
    with con() as c:
        out = STEPS[a.step](c)
    print(json.dumps(out, default=str, indent=1)) if a.json else show(a.step, out)


if __name__ == "__main__":
    main()
