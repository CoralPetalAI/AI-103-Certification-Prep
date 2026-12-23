"""Lesson 6.4: Nexa Air's passenger-rights and fare rules as code, the "passenger-rights rules engine" the policy
assistant brief lists among its tools.

The rules come from Nexa Air's policy library (Datasets/documents/policy/): the Compensation and Goodwill Policy, the
UK261 and EU261 pages, the US Department of Transportation page and the Refund Policy, all 2026 editions. Nexa Air is a
US airline, so:

- US DOT rules apply to every flight, and they require no compensation for delays or cancellations;
- UK261 applies only to flights departing the UK, and EU261 only to flights departing the EU;
- compensation is due when the flight arrives 3 hours or more late, or is canceled, unless extraordinary circumstances
  caused it (severe weather, air traffic control restrictions, security threats); a technical fault, a crew shortage
  or Nexa Air's own systems are not extraordinary;
- every Nexa Air flight from the UK or the EU is longer than 3,500 km, so one band applies: the full amount from 4 hours
  late or a cancellation, half from 3 hours to under 4 (UK261 GBP 520 or 260, EU261 EUR 600 or 300);
- goodwill (any flight, within Nexa Air's control): a delay of 3 to 6 hours, a USD 50 travel credit or 5,000 NexaMiles;
  6 hours or more, USD 100 or 10,000 NexaMiles; a proposal an advisor approves, never a promise.

The engine decides; a language model only reads the traveler's message and explains the decision (lesson_6_4_orchestrate.py).
The same inputs always give the same decision, so the engine can be tested and can audit past decisions
(lesson_6_4_audit_decisions.py). One thing the data doesn't hold: when a cancellation was announced. EU261 and UK261 excuse a
cancellation announced at least 14 days ahead; the engine flags that check for the advisor instead of guessing.

Lab 6.4 in Resources/ has you add one more rule. Keep this file's name: the other two scripts import it.
"""
from dataclasses import dataclass

EXTRAORDINARY = {"weather", "air traffic control", "security"}   # outside Nexa Air's control
AMOUNTS = {"UK261": ("GBP", 520, 260), "EU261": ("EUR", 600, 300)}
PLANNING_RATES_USD = {"USD": 1.0, "EUR": 1.10, "GBP": 1.30}       # Nexa Air's fixed planning rates, for reporting only


@dataclass
class Flight:
    origin_region: str            # "US", "UK" or "EU": where the flight departs
    status: str                   # "operated", "canceled" or "diverted"
    arrival_delay_min: int | None  # minutes late at arrival (None when canceled)
    cause: str | None             # the delay cause on the flight record


def rule_for(flight):
    """Which passenger-rights rule can require compensation: it depends on where the flight departs."""
    return {"UK": "UK261", "EU": "EU261"}.get(flight.origin_region)


def compensation(flight):
    """The compensation a UK261 or EU261 claim is due on this flight: a decision with its reasons."""
    rule = rule_for(flight)
    if rule is None:
        return {"due": False, "rule": None, "amount": 0, "currency": None,
                "reason": "US departure: UK261 and EU261 don't cover it, and US rules require no compensation"}
    canceled = flight.status == "canceled"
    late = flight.arrival_delay_min or 0
    if not canceled and late < 180:
        return {"due": False, "rule": rule, "amount": 0, "currency": None, "reason": "arrived less than 3 hours late"}
    if flight.cause in EXTRAORDINARY:
        return {"due": False, "rule": rule, "amount": 0, "currency": None,
                "reason": f"extraordinary circumstances ({flight.cause})"}
    currency, full, half = AMOUNTS[rule]
    amount = full if canceled or late >= 240 else half
    return {"due": True, "rule": rule, "amount": amount, "currency": currency,
            "reason": "canceled" if canceled else f"arrived {late // 60} h {late % 60} min late",
            "check_notice": canceled}  # a cancellation announced 14 days or more ahead isn't due: the advisor checks


def goodwill(flight, delay_min):
    """Nexa Air's own goodwill guide for a late flight: a proposal for an advisor to approve, on any flight.
    For a cancellation the notice given decides it, which the data doesn't hold: the advisor checks."""
    if flight.cause in EXTRAORDINARY or delay_min is None or delay_min < 180:
        return None
    if delay_min < 360:
        return {"credit_usd": 50, "or_nexamiles": 5000, "needs_approval": True}
    return {"credit_usd": 100, "or_nexamiles": 10000, "needs_approval": True}


def usd(amount, currency):
    return round(amount * PLANNING_RATES_USD[currency], 2) if currency else 0.0


# ---------------------------------------------------------------- fares (Refund Policy, 2026 edition)
FARE_CANCEL = {  # what a traveler gets back when they cancel by choice, by fare brand
    "Saver": "no refund (taxes and government fees refunded on request)",
    "Main": "travel credit for the full value",
    "Main Flex": "refund to the original payment",
    "Premium": "refund to the original payment",
    "Business": "refund to the original payment",
}


def refund(reason, fare_brand, domestic=True, change_hours=0.0):
    """What the Refund Policy gives back. Canceled or significantly changed flights: a refund on every fare."""
    significant = change_hours >= (3 if domestic else 6)
    if reason == "canceled" or (reason == "schedule change" and significant):
        return {"refund": "full refund to the original payment, started automatically", "fare_brand_matters": False}
    if reason == "schedule change":
        return {"refund": "not a significant change: free move to another Nexa Air flight", "fare_brand_matters": False}
    return {"refund": FARE_CANCEL[fare_brand], "fare_brand_matters": True}
