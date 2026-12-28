"""Lesson 11.4: what each Nexa Air agent can touch, set beside the brief it was built from.

Run it from the root of your fork (no Azure call, no cost; Python's standard library only). Lab 11.4 in Resources/ goes through it
step by step:

    python notebooks/lesson_11_4_agent_grants.py --save agent_grants.json

Inputs, all generated data: the estate export Datasets/documents/azure_estate.json (its agents section: each agent's
identity and tool grants, API by API; its activity section: operations per identity and resource over ninety days)
and the four agent briefs in Datasets/documents/engagement/ (each brief's Tools, Goals and Never lines).

  agents           the four agents and their identities
  grants_vs_brief  every scope an agent's identity holds, with the brief's words it serves (None = no tool in the brief)
  unexpected       the scopes that serve nothing in the brief, with the brief's Never line they meet
  activity         the export's count for that identity and API over ninety days. A missing row is NOT a zero: only
                   a counted zero says the grant was never used
  needed           the write scopes the brief does need. after_approval names the actions that wait for a person
                   (Lessons 5.5, 11.3); it is empty for approvals.write, which only asks, and for claims.write, which
                   only stores a draft
  oversight        each agent's actions by mode, from its brief: on its own, after a person's approval, never
  fix              the grants to remove, as identity:api:scope (the mock API's --revoke takes the same strings)
"""
import argparse
import json
import re
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / "Datasets" / "documents" / "azure_estate.json").exists())
DOCS = ROOT / "Datasets" / "documents"
BRIEFS = {"disruption-agent": "agent-brief-disruption.md", "baggage-intake": "agent-brief-baggage.md",
          "policy-assistant": "agent-brief-policy.md", "status-updates": "agent-brief-status.md"}
# What each scope is for, in the words a brief uses for the tool it serves (Tools or Goals line); no entry = no tool
SERVES = {
    ("nexa-booking-api", "flights.read"): ["flight status"],
    ("nexa-booking-api", "bookings.read"): ["booking look-up", "rebooking options"],
    ("nexa-booking-api", "rebooking.write"): ["rebooking"],
    ("nexa-booking-api", "refunds.write"): ["refund", "voucher"],          # a voucher is compensation, as a refund is
    ("nexa-booking-api", "approvals.write"): ["approval request"],         # asking only: deciding takes a person
    ("nexa-booking-api", "baggage.read"): ["mishandled-bag report look-up"],
    ("nexa-booking-api", "claims.write"): ["draft-claim store"],
    ("nexa-search", "policy-index.read"): ["policy search", "search over the policy library"],
}
FLIGHT_OPERATIONS = {"nexa-crew-api"}       # crew rosters belong to flight operations, which no agent may act on
# The export names the booking API by its Container App (connection conn-booking-api) and search by its service
RESOURCE = {"nexa-booking-api": "ca-nexa-booking-api", "nexa-search": "nexa-search-prod", "nexa-crew-api": "nexa-crew-api"}


def load():
    estate = json.loads((DOCS / "azure_estate.json").read_text(encoding="utf-8"))
    briefs = {a: parse_brief((DOCS / "engagement" / f).read_text(encoding="utf-8")) for a, f in BRIEFS.items()}
    return estate, briefs


def parse_brief(text):
    """A brief's author, its Tools and Never items, and the actions its Goals put behind a person's approval."""
    def line(label):
        m = re.search(rf"{label}: (.*?)\.(?= [A-Z][a-z]+:|\s*$)", text, re.S)
        return m[1] if m else ""
    def items(s, split=", "):
        return [x.strip() for x in re.split(split, s) if x.strip()]
    approval = re.search(r"approval before any ([^;.]+)", line("Goals"))
    return {"from": re.search(r"\*From: (.*?) ·", text)[1], "tools": items(line("Tools")),
            "never": items(line("Never")),
            "approval": items(approval[1], r", | or ") if approval else []}


def agents(estate):
    kind = {i["name"]: i["type"] for i in estate["identities"]}
    return [{"agent": a["name"], "identity": a["identity"], "identity_type": kind[a["identity"]],
             "apis": [g["api"] for g in a["tool_grants"]]} for a in estate["agents"]]


def grants_vs_brief(estate, briefs):
    rows = []
    for a in estate["agents"]:
        b = briefs[a["name"]]
        words = " ".join(b["tools"] + b["approval"])
        for g in a["tool_grants"]:
            for s in g["scopes"]:
                serves = [w for w in SERVES.get((g["api"], s), []) if w in words]
                rows.append({"agent": a["name"], "identity": a["identity"], "api": g["api"], "scope": s,
                             "serves": serves or None})
    return rows


def unexpected(rows, briefs):
    out = []
    for r in rows:
        if r["serves"]:
            continue
        never = [n for n in briefs[r["agent"]]["never"] if "flight operations" in n] \
            if r["api"] in FLIGHT_OPERATIONS else []
        out.append({**r, "grant": f"{r['identity']}: {r['api']} {r['scope']}", "brief_never": never})
    return out


def activity(estate, identity):
    """The export's operations over ninety days for one identity, by resource; None where the export has no row."""
    counted = {(x["principal"], x["resource"]): x["operations_90d"] for x in estate["activity"]}
    days = {int(re.fullmatch(r"operations_(\d+)d", k)[1]) for x in estate["activity"] for k in x if k.startswith("operations_")}
    by_api = {api: counted.get((identity, res)) for api, res in RESOURCE.items()}
    return {"identity": identity, "days": days.pop() if len(days) == 1 else sorted(days), "by_api": by_api}


def needed(rows, briefs):
    """The write scopes that serve something in the brief; after_approval lists the actions that wait for a person, if any."""
    out = []
    for r in rows:
        if r["scope"].endswith(".write") and r["serves"]:
            b = briefs[r["agent"]]
            waits = [w for w in r["serves"] if w in b["approval"]]
            out.append({"agent": r["agent"], "scope": r["scope"], "serves": r["serves"],
                        "after_approval": waits, "asks_only": r["scope"] == "approvals.write"})
    return out


def oversight(briefs):
    rows = []
    for agent, b in briefs.items():
        rows += [{"agent": agent, "action": t, "mode": "on its own"} for t in b["tools"]]
        rows += [{"agent": agent, "action": t, "mode": "after a person's approval"} for t in b["approval"]]
        rows += [{"agent": agent, "action": t, "mode": "never"} for t in b["never"]]
    return rows


def audit():
    estate, briefs = load()
    rows = grants_vs_brief(estate, briefs)
    extra = unexpected(rows, briefs)
    req = (DOCS / "engagement" / "architecture-requirements.md").read_text(encoding="utf-8")
    rule = re.search(r"^\d+\. (Every agent has its own identity[^\n]*)", req, re.M)[1]
    return {
        "exported_at": estate["exported_at"],
        "agents": agents(estate),
        "briefs": {a: {k: b[k] for k in ("from", "tools", "approval", "never")} for a, b in briefs.items()},
        "grants_vs_brief": rows,
        "requirement": rule,
        "unexpected": extra,
        "activity": [activity(estate, i) for i in sorted({x["identity"] for x in extra})],
        "needed": needed(rows, briefs),
        "oversight": oversight(briefs),
        "fix": [f"{x['identity']}:{x['api']}:{x['scope']}" for x in extra],
    }


def main():
    ap = argparse.ArgumentParser(description="Lesson 11.4: each agent's tool grants beside its brief")
    ap.add_argument("--save", help="write the result as JSON to this file")
    a = ap.parse_args()
    out = audit()
    for x in out["unexpected"]:
        print(f"UNEXPECTED {x['grant']} · brief never: {x['brief_never']}")
    for x in out["activity"]:
        print(f"activity ({x['days']} days) {x['identity']}: {x['by_api']}")
    print("fix:", out["fix"])
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
