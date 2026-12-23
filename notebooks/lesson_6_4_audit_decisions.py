"""Lesson 6.4: audit every 2025 and 2026 decision on a UK261 or EU261 compensation claim with the rules engine.

    python notebooks/lesson_6_4_audit_decisions.py --save audit.json

Each decision is joined to its flight (where it departed, how late it arrived, the cause) and decided again by
rules_engine.compensation(). A decision is wrong when advisors paid a claim the rules don't cover, or refused one the
rules make due. Money is shown in US dollars at Nexa Air's planning rates (rules_engine.PLANNING_RATES_USD): what was
paid wrongly, and what the refused travelers were due. No model, no Azure: the engine is plain Python. Lab 6.4 in
Resources/ says what to look for.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from nexa.db import connect  # noqa: E402
from rules_engine import Flight, compensation, usd  # noqa: E402

DECISIONS = """
SELECT c.decision_id, c.claim_regime, c.decision, c.paid_usd, c.decided_on, c.arrival_delay_min,
       f.status, f.delay_cause, f.origin, f.destination, o.region AS origin_region, d.region AS destination_region
FROM compensation_decisions c
JOIN flights f USING (flight_id)
JOIN airports o ON o.airport_code = f.origin
JOIN airports d ON d.airport_code = f.destination
ORDER BY c.decision_id"""


def audit():
    with connect() as con:
        rows = con.sql(DECISIONS).fetchall()
    cols = ("decision_id", "claim_regime", "decision", "paid_usd", "decided_on", "arrival_delay_min", "status",
            "cause", "origin", "destination", "origin_region", "destination_region")
    wrong_paid, wrong_refused, routes = [], [], Counter()
    for r in map(lambda x: dict(zip(cols, x)), rows):
        flight = Flight(r["origin_region"], r["status"], r["arrival_delay_min"], r["cause"])
        verdict = compensation(flight)
        if r["decision"] == "paid" and not verdict["due"]:
            wrong_paid.append((r, verdict))
            kind = "within the US" if r["destination_region"] == "US" else f"US to {r['destination_region']}"
            routes[kind] += 1
        elif r["decision"] == "refused" and verdict["due"]:
            wrong_refused.append((r, verdict))
    paid_rules = Counter(v["reason"].split(":")[0] for _, v in wrong_paid)
    return {
        "decisions": len(rows), "first_decided": str(min(r[4] for r in rows)), "last_decided": str(max(r[4] for r in rows)),
        "paid": sum(r[2] == "paid" for r in rows),
        "wrong": {"total": len(wrong_paid) + len(wrong_refused), "paid_not_covered": len(wrong_paid),
                  "refused_but_due": len(wrong_refused)},
        "usd": {"paid_wrongly": round(sum(r["paid_usd"] for r, _ in wrong_paid), 2),
                "refused_wrongly": round(sum(usd(v["amount"], v["currency"]) for _, v in wrong_refused), 2)},
        "wrong_paid_reasons": dict(paid_rules),
        "wrong_paid_routes": dict(routes),
        "wrong_refused_rules": dict(Counter(v["rule"] for _, v in wrong_refused)),
        "examples": {"paid_not_covered": wrong_paid[0][0]["decision_id"], "refused_but_due": wrong_refused[0][0]["decision_id"]},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save")
    a = ap.parse_args()
    result = audit()
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1, default=str))


if __name__ == "__main__":
    main()
