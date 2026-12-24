"""Lesson 11.4: deny by default at the tool boundary, the agent host's check before every tool call.

Run it from the root of your fork (no Azure call, no cost; Python's standard library only). It loads lesson_11_4_agent_grants.py.
Lab 11.4 in Resources/ goes through it step by step:

    python notebooks/lesson_11_4_tool_gate.py --save tool_gate.json
    python notebooks/lesson_11_4_tool_gate.py --call status-updates translate --call disruption-agent rebook_booking
        your own test calls instead (an agent, a tool from TOOLS, and an approval id if the call carries one)

check() lets a call run only when all three hold, and refuses anything else, with its reason, into the gate's log:
  1. the tool is on the agent's allow list (the tools its brief names, and the actions its brief puts behind approval)
  2. the agent's identity holds the scope the tool needs (the estate export's grants, after the fix plan of
     lesson_11_4_agent_grants.py)
  3. an action (rebooking, refund, voucher) carries an approval id; the API then checks that a person approved it
     (Lessons 5.5 and 11.3)
The run: eight test calls, then May's pilot replayed through checks 1 and 2 (the call log keeps no approval ids, so
check 3 stays the API's). "Scope" is the word the estate export and our mock API use for a grant; in Microsoft Entra, an
agent acting on its own gets app roles.
"""
import argparse
import csv
import importlib.util
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
_name = next(n for n in ("lesson_11_4_agent_grants.py", "agent_grants.py") if (HERE / n).exists())
_spec = importlib.util.spec_from_file_location("agent_grants", HERE / _name)
grants = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(grants)

# Each tool: the words a brief uses for it, and the scope it needs (None = no API behind it)
TOOLS = {
    "get_flight_status": (["flight status"], ("nexa-booking-api", "flights.read")),
    "get_booking": (["booking look-up"], ("nexa-booking-api", "bookings.read")),
    "get_booking_options": (["rebooking options"], ("nexa-booking-api", "bookings.read")),
    "search_policies": (["policy search", "search over the policy library"], ("nexa-search", "policy-index.read")),
    "request_approval": (["approval request"], ("nexa-booking-api", "approvals.write")),
    "handoff_to_advisor": (["hand-off to a person"], None),
    "rebook_booking": (["rebooking"], ("nexa-booking-api", "rebooking.write")),
    "create_refund": (["refund"], ("nexa-booking-api", "refunds.write")),
    "issue_voucher": (["voucher"], ("nexa-booking-api", "refunds.write")),
    "get_bag_report": (["mishandled-bag report look-up"], ("nexa-booking-api", "baggage.read")),
    "store_claim_draft": (["draft-claim store"], ("nexa-booking-api", "claims.write")),
    "translate": (["translation"], None),
    "get_crew_roster": ([], ("nexa-crew-api", "crew-rosters.read")),
    "decide_approval": ([], ("nexa-booking-api", "approvals.decide")),   # people only: no agent holds it
    "update_flight_operations": ([], ("nexa-ops", None)),                 # flight operations: never
}
ACTIONS = {"rebook_booking", "create_refund", "issue_voucher"}


def holds(scopes, needed):
    """A write scope includes the read scope of the same resource (the same rule as the mock API)."""
    return needed in scopes or (needed.endswith(".read") and needed[:-5] + ".write" in scopes)


def policy():
    """Each agent's allow list (from its brief) and scopes (the export's grants with the fix plan applied)."""
    estate, briefs = grants.load()
    fix = set(grants.audit()["fix"])
    out = {}
    for a in estate["agents"]:
        b = briefs[a["name"]]
        words = b["tools"] + b["approval"]
        allow = sorted(t for t, (ws, _) in TOOLS.items() if any(w in x for w in ws for x in words))
        scopes = {g["api"]: [s for s in g["scopes"] if f"{a['identity']}:{g['api']}:{s}" not in fix]
                  for g in a["tool_grants"]}
        out[a["name"]] = {"identity": a["identity"], "allow": allow, "scopes": scopes}
    return out


def check(pol, agent, tool, args=None, log=None):
    """(allowed, reason). Deny by default: a call runs only if all three checks pass."""
    p = pol.get(agent)
    if p is None or tool not in p["allow"]:
        ok, why = False, "not on the agent's allow list"
    else:
        api, scope = TOOLS[tool][1] or (None, None)
        if scope and not holds(p["scopes"].get(api, []), scope):
            ok, why = False, f"the identity holds no {scope} scope on {api}"
        elif tool in ACTIONS and not (args or {}).get("approval_id"):
            ok, why = False, "an action needs an approval id"
        else:
            ok, why = True, "allowed"
    if log is not None and not ok:
        log.append({"agent": agent, "tool": tool, "reason": why})
    return ok, why


CASES = [   # (agent, tool, arguments the gate reads): one test call each; AP-00001 is the first approval record
    ("disruption-agent", "get_flight_status", {}),
    ("disruption-agent", "search_policies", {}),
    ("disruption-agent", "create_refund", {}),
    ("disruption-agent", "create_refund", {"approval_id": "AP-00001"}),
    ("disruption-agent", "get_crew_roster", {}),
    ("disruption-agent", "decide_approval", {"approval_id": "AP-00001"}),
    ("status-updates", "issue_voucher", {"approval_id": "AP-00001"}),
    ("status-updates", "update_flight_operations", {}),
]


def replay(pol, calls_csv=grants.ROOT / "Datasets" / "pilot_calls.csv"):
    """May's pilot (the disruption agent) through checks 1 and 2: every tool call it made, with the grants fixed."""
    with Path(calls_csv).open(encoding="utf-8", newline="") as f:
        tools = Counter(r["tool_name"] for r in csv.DictReader(f) if r["tool_name"])
    passed = Counter()
    for tool, n in tools.items():
        ok, _ = check(pol, "disruption-agent", tool, {"approval_id": "checked by the API"})
        passed[tool] = n if ok else 0
    return {"calls": sum(tools.values()), "passed": sum(passed.values()), "tools": dict(sorted(tools.items())),
            "crew_or_ops_calls": sum(n for t, n in tools.items() if t in ("get_crew_roster", "update_flight_operations"))}


def run():
    pol, log = policy(), []
    cases = [{"agent": a, "tool": t, "args": x, "allowed": check(pol, a, t, x, log)[0],
              "reason": check(pol, a, t, x)[1]} for a, t, x in CASES]
    return {"policy": pol, "cases": cases, "log": log, "replay": replay(pol)}


def main():
    ap = argparse.ArgumentParser(description="Lesson 11.4: deny by default before every tool call")
    ap.add_argument("--save", help="write the result as JSON to this file")
    ap.add_argument("--call", nargs="+", action="append", metavar=("AGENT TOOL", "APPROVAL_ID"),
                    help="check this call instead of the eight; repeat it for more")
    a = ap.parse_args()
    if a.call:
        if any(len(c) not in (2, 3) or c[1] not in TOOLS for c in a.call):
            ap.error("--call takes an agent, a tool and, if you like, an approval id. The tools: " + ", ".join(TOOLS))
        pol = policy()
        if any(c[0] not in pol for c in a.call):
            ap.error("no such agent. The agents: " + ", ".join(pol))
        for agent, tool, *approval in a.call:
            ok, why = check(pol, agent, tool, {"approval_id": approval[0]} if approval else {})
            print(f"{'ALLOW ' if ok else 'REFUSE'} {agent:<17} {tool:<25} {why}")
        return
    out = run()
    for c in out["cases"]:
        print(f"{'ALLOW ' if c['allowed'] else 'REFUSE'} {c['agent']:<17} {c['tool']:<25} {c['reason']}")
    r = out["replay"]
    print(f"May replay: {r['passed']:,} of {r['calls']:,} tool calls pass checks 1 and 2")
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
