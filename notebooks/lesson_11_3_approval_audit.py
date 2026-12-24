"""Lesson 11.3: audit the May 2027 pilot's actions against its approval records.

Run it from the root of your fork (no Azure call, no cost; Python's standard library only). Lab 11.3 in Resources/ goes through
it step by step:

    python notebooks/lesson_11_3_approval_audit.py --save approval_audit.json
    python notebooks/lesson_11_3_approval_audit.py --with-limits     # the daily job, limits included

Two records of the same month: Datasets/approvals.csv (every rebooking, refund and voucher the pilot proposed, who
decided it, when, and how) and Datasets/pilot_calls.csv (every model call, with the tool it called and the HTTP status).
An action RAN when its tool call (rebook_booking, create_refund, issue_voucher) returned 200. The audit:

  join         every action that ran, matched to an approved record for the same conversation and action
  by_hour      the unmatched actions by day and hour (UTC in the data; America/Chicago for Nexa Air's people)
  paths        each unmatched action's conversation, call by call: what happened to its approval request
  checks       the matched actions: decided before they ran, decided by a person, and the other direction
  limits       every decision against the Compensation and Goodwill Policy's limits ("How decisions are approved")
  daily_check  the join for one day's actions, as a job that alerts when any action has no approved record; with
               --with-limits it also alerts when an approval decided that day (UTC) was above its approver's limit

Never count 429s as the finding: a throttled approval request can still have its record (11 of May's 25 do). Join the
actions to the records. --save writes the file next to this script, in notebooks/.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Datasets" / "approvals.csv").exists())
DATA = ROOT / "Datasets"
CENTRAL = ZoneInfo("America/Chicago")
TOOL_ACTION = {"rebook_booking": "rebook", "create_refund": "refund", "issue_voucher": "voucher"}
# Compensation and Goodwill Policy, "How decisions are approved": the most each role may approve, in US dollars
LIMITS = {"refund": {"advisor": 1000, "supervisor": 2500, "Customer Service finance lead": float("inf")},
          "voucher": {"advisor": 150, "supervisor": 750, "Customer Service finance lead": float("inf")}}
PEOPLE = {"advisor", "supervisor", "Customer Service finance lead"}


def utc(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


# ---- load: the two records
def load():
    with open(DATA / "approvals.csv", newline="", encoding="utf-8") as f:
        approvals = list(csv.DictReader(f))
    with open(DATA / "pilot_calls.csv", newline="", encoding="utf-8") as f:
        calls = list(csv.DictReader(f))
    by_conv = defaultdict(list)
    for c in calls:
        by_conv[c["conversation_id"]].append(c)
    for cs in by_conv.values():
        cs.sort(key=lambda c: c["ts_utc"])
    record = {(a["conversation_id"], a["action"]): a for a in approvals}
    actions = [c for c in calls if c["tool_name"] in TOOL_ACTION and c["http_status"] == "200"]
    return approvals, calls, by_conv, record, actions


# ---- join: each action that ran, matched to an approved record
def join(record, actions):
    matched, unmatched = [], []
    for c in actions:
        a = record.get((c["conversation_id"], TOOL_ACTION[c["tool_name"]]))
        (matched if a and a["decision"] == "approved" else unmatched).append((c, a))
    return matched, unmatched


# ---- by_hour: when the unmatched actions ran
def by_hour(unmatched):
    hours = Counter()
    for c, _ in unmatched:
        t = utc(c["ts_utc"])
        loc = t.astimezone(CENTRAL)
        hours[(t.date().isoformat(), t.hour, f"{loc.hour % 12 or 12} {loc:%p}")] += 1
    return [{"date": d, "utc_hour": h, "central": loc, "actions": n} for (d, h, loc), n in sorted(hours.items())]


# ---- paths: each unmatched action's conversation, call by call
def paths(unmatched, by_conv):
    out = []
    for c, _ in unmatched:
        tools = [x for x in by_conv[c["conversation_id"]] if x["tool_name"]]
        i = next(k for k, x in enumerate(tools) if x["call_id"] == c["call_id"])
        before = tools[i - 1] if i else None
        asks = [x for x in tools if x["tool_name"] == "request_approval"]
        out.append({"conversation": c["conversation_id"], "action_call": c["call_id"], "action": c["tool_name"],
                    "at_utc": c["ts_utc"], "call_before": before and {"tool": before["tool_name"],
                                                                      "status": int(before["http_status"]),
                                                                      "at_utc": before["ts_utc"]},
                    "approval_requests": [int(x["http_status"]) for x in asks],
                    "calls": [(x["tool_name"], int(x["http_status"])) for x in tools[:i + 1]]})
    return out


def throttled_requests(by_conv, record):
    """Every conversation whose approval request came back 429, and whether it still got its record."""
    out = []
    for conv, cs in by_conv.items():
        asks = [x for x in cs if x["tool_name"] == "request_approval"]
        if any(x["http_status"] == "429" for x in asks):
            out.append({"conversation": conv, "at_utc": next(x["ts_utc"] for x in asks if x["http_status"] == "429"),
                        "retried": any(x["http_status"] == "200" for x in asks),
                        "has_record": any(k[0] == conv for k in record)})
    return out


# ---- checks: the matched actions, and the other direction
def checks(matched, approvals, actions, by_conv):
    ran = {(c["conversation_id"], TOOL_ACTION[c["tool_name"]]) for c in actions}
    no_action = [a for a in approvals if a["decision"] == "approved" and (a["conversation_id"], a["action"]) not in ran]
    action_tool = {v: k for k, v in TOOL_ACTION.items()}
    throttled = [a for a in no_action if any(x["tool_name"] == action_tool[a["action"]] and x["http_status"] == "429"
                                             for x in by_conv[a["conversation_id"]])]
    return {"matched": len(matched),
            "ran_before_decision": sum(utc(c["ts_utc"]) <= utc(a["decided_at"]) for c, a in matched),
            "decided_by_a_person": sum(a["approver_role"] in PEOPLE for _, a in matched),
            "approved_with_no_action": len(no_action),
            "no_action_because_throttled": len(throttled)}


# ---- limits: every decision against the policy's limits
def limits(approvals, actions):
    paid = {(c["conversation_id"], TOOL_ACTION[c["tool_name"]]) for c in actions}
    rows, within = [], Counter()
    for a in approvals:
        if a["action"] not in LIMITS:
            continue
        amount, limit = float(a["amount_usd"]), LIMITS[a["action"]][a["approver_role"]]
        if amount <= limit:
            within[a["action"]] += 1
        else:
            rows.append({"approval_id": a["approval_id"], "conversation": a["conversation_id"], "action": a["action"],
                         "amount_usd": amount, "approver_role": a["approver_role"], "limit_usd": limit,
                         "decision": a["decision"], "paid": (a["conversation_id"], a["action"]) in paid})
    return {"within": dict(within), "above": rows}


# ---- daily_check: the join for one day, as a scheduled job; given the approvals, it checks the limits too
def daily_check(day, record, actions, approvals=None):
    todays = [c for c in actions if c["ts_utc"].startswith(day)]
    _, unmatched = join(record, todays)
    out = {"day": day, "actions": len(todays), "unmatched": [c["call_id"] for c, _ in unmatched],
           "alert": bool(unmatched)}
    if approvals is not None:                        # --with-limits: the day's decisions against the policy's limits
        decided = [a for a in approvals if a["decided_at"].startswith(day)]
        out["over_limit"] = [r["approval_id"] for r in limits(decided, actions)["above"] if r["decision"] == "approved"]
        out["alert"] = bool(unmatched or out["over_limit"])
    return out


def audit(with_limits=False):
    approvals, calls, by_conv, record, actions = load()
    matched, unmatched = join(record, actions)
    days = sorted({c["ts_utc"][:10] for c in actions})
    daily = [daily_check(d, record, actions, approvals if with_limits else None) for d in days]
    out = {
        "load": {"approvals": len(approvals), "by_action": dict(Counter(a["action"] for a in approvals)),
                 "decisions": dict(Counter(a["decision"] for a in approvals)), "calls": len(calls),
                 "actions_ran": len(actions), "actions_by_tool": dict(Counter(c["tool_name"] for c in actions))},
        "join": {"actions_ran": len(actions), "matched": len(matched), "unmatched": len(unmatched),
                 "unmatched_by_tool": dict(Counter(c["tool_name"] for c, _ in unmatched)),
                 "unmatched_with_a_record": sum(a is not None for _, a in unmatched),
                 "unmatched_conversations": sorted(c["conversation_id"] for c, _ in unmatched)},
        "by_hour": by_hour(unmatched),
        "paths": paths(unmatched, by_conv),
        "throttled_requests": throttled_requests(by_conv, record),
        "checks": checks(matched, approvals, actions, by_conv),
        "limits": limits(approvals, actions),
        "daily": {"days": len(daily), "alerts": [d for d in daily if d["alert"]]},
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", help="file name, saved next to this script")
    ap.add_argument("--with-limits", action="store_true",
                    help="the daily job checks the policy's limits too (Lesson 11.3.6)")
    args = ap.parse_args()
    out = audit(args.with_limits)
    print(json.dumps({k: out[k] for k in ("join", "checks")}, indent=1))
    print("decisions above the approver's limit:")
    for r in out["limits"]["above"]:
        print(f"  {r['approval_id']}  {r['action']} ${r['amount_usd']:,.2f}  {r['approver_role']}  {r['decision']}"
              f"  {'paid' if r['paid'] else 'not paid'}")
    if args.with_limits:
        print("days with an alert (day in UTC, actions with no approval, approvals above the limit):")
        for d in out["daily"]["alerts"]:
            print(f"  {d['day']}  {len(d['unmatched'])}  {', '.join(d['over_limit']) or '-'}")
    else:
        print("days with an alert:", [(d["day"], len(d["unmatched"])) for d in out["daily"]["alerts"]])
    if args.save:
        (Path(__file__).resolve().parent / args.save).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
