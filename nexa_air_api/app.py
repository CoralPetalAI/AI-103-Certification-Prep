"""Nexa Air's mock booking API: the endpoints Module 5's agents call, over the generated data.

Deterministic: the same request on the same data gives the same answer. A replay clock decides what "now" is
(default 22 Dec 2026, 08:00 in Kansas City = 14:00 UTC, the storm's second day). Three look-ups are the Lesson 4.4
functions (rebooking_tools.py), unchanged, and a fourth lists the flights between two airports; their operation ids
(get_flight_status, find_flights, get_booking, get_booking_options) are the tool names Nexa Air's agents use; a
refund quote (Lesson 5.4) prices the unused part of a ticket after a cancellation. What is new are the actions that
change something, a rebooking, a refund and a goodwill voucher, and the approvals they need: the API refuses each
without an approved approval_id, whoever calls it, no approval may be decided by the identity that asked for it, and
no one approves above their limit (Nexa Air's Compensation and Goodwill Policy, "How decisions are approved"). A
fault profile returns 429, 503 and slow answers on a fixed schedule (Lesson 5.5). Every call is appended to a JSON
Lines audit log (Lesson 11.3 adds the caller, from the X-Caller header, and the approval id, so a trace joins the
API's record; both are null when absent). State (approvals, rebookings, refunds, vouchers) lives in memory and starts
empty on each start.

Start it from the root of your fork, after `python generate_data.py`: `python -m nexa_air_api`. It needs
notebooks/rebooking_tools.py (Lesson 4.4). Lab 5.1 in Resources/ shows you how.
"""
import hashlib
import importlib.util
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi import Path as PathParam
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

_HERE = Path(__file__).resolve()
_TOOLS = next(p / "rebooking_tools.py" for p in (_HERE.parents[1], _HERE.parents[2] / "Lesson 4.4",
                                                 _HERE.parents[1] / "notebooks") if (p / "rebooking_tools.py").exists())
_spec = importlib.util.spec_from_file_location("rebooking_tools", _TOOLS)
lookups = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lookups)

# Who may approve what (Compensation and Goodwill Policy, "How decisions are approved"): refunds above $1,000 need a
# supervisor, above $2,500 the Customer Service finance lead; goodwill (a voucher) up to $150 an advisor, up to $750 a
# supervisor, more the finance lead.
REFUND_LIMITS = {"advisor": 1000, "supervisor": 2500, "finance_lead": float("inf")}
GOODWILL_LIMITS = {"advisor": 150, "supervisor": 750, "finance_lead": float("inf")}
FAULTS = {  # profile -> {endpoint: {call number: fault}}: the same calls fail on every run
    "off": {},
    "lesson": {"options": {1: 503}, "rebook": {1: 429}, "flight": {2: "slow"}},
    "chaos": {"options": {1: 503, 3: 503}, "rebook": {1: 429, 2: 429}, "flight": {1: "slow", 2: 503},
              "booking": {2: 503}, "refund": {1: 503}, "voucher": {1: 503}},
}


class ApprovalRequest(BaseModel):
    action: Literal["rebook", "refund", "voucher"] = Field(description="What the person is asked to approve")
    booking_reference: str = Field(description="The six-character booking reference")
    summary: str = Field(description="What the agent proposes, in one sentence")
    amount_usd: float = Field(0, description="Amount in US dollars; 0 for a rebooking")
    requested_by: str = Field(description="The agent or person asking")


class ApprovalDecision(BaseModel):
    decision: Literal["approved", "refused"]
    approver: str
    approver_role: Literal["advisor", "supervisor", "finance_lead"]


class RebookRequest(BaseModel):
    last_name: str
    flights: list[str] = Field(description="The option's flights, as returned by the options endpoint")
    departs_utc: str
    approval_id: str | None = None


class RefundRequest(BaseModel):
    booking_reference: str
    amount_usd: float
    reason: str
    approval_id: str | None = None


class VoucherRequest(BaseModel):
    booking_reference: str
    amount_usd: float = Field(description="Goodwill value in US dollars")
    reason: str
    approval_id: str | None = None


REF = PathParam(description="The six-character booking reference")
LAST = Query(description="The traveler's last name, as on the booking")


def create_app(clock=None, faults="off", audit="nexa_air_api_audit.jsonl"):
    app = FastAPI(title="Nexa Air booking API (mock)", version="1.0",
                  description="Flight status, bookings, rebooking options, approvals, rebookings and refunds "
                              "for Nexa Air travelers, at the storm replay clock.")
    if clock:
        lookups.CLOCK = datetime.fromisoformat(clock.replace("Z", "+00:00")).astimezone(timezone.utc)
    state = {"approvals": {}, "rebookings": {}, "refunds": {}, "vouchers": {}, "idempotency": {}, "calls": {}}
    schedule = FAULTS[faults]
    audit_path = Path(audit) if audit else None

    def fault(endpoint):
        n = state["calls"][endpoint] = state["calls"].get(endpoint, 0) + 1
        f = schedule.get(endpoint, {}).get(n)
        if f == "slow":
            time.sleep(3)
        elif f == 429:
            raise HTTPException(429, "too many requests: retry after 1 second", headers={"Retry-After": "1"})
        elif f == 503:
            raise HTTPException(503, "the booking system is busy: try again shortly")

    def new_id(prefix, *parts):
        return prefix + hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8].upper()

    @app.middleware("http")
    async def audit_log(request: Request, call_next):
        sent = await request.body() if audit_path and request.method == "POST" else b""
        response = await call_next(request)
        if audit_path:
            # Lesson 11.3: who called (the X-Caller header, until Lesson 11.4's scoped tokens) and under which
            # approval (the action's body, the approval's path, or a new approval's answer), so the trace can join it
            path, approval_id = request.url.path, None
            if path.startswith("/approvals/"):
                approval_id = path.split("/")[2]
            elif sent.lstrip().startswith(b"{"):
                approval_id = json.loads(sent).get("approval_id")
            if path == "/approvals" and response.status_code == 201:
                answer = b"".join([chunk async for chunk in response.body_iterator])
                response = Response(answer, response.status_code, response.headers, response.media_type)
                approval_id = json.loads(answer).get("approval_id")
            with audit_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "method": request.method, "path": request.url.path,
                                    "query": str(request.url.query), "status": response.status_code,
                                    "caller": request.headers.get("x-caller"), "approval_id": approval_id}) + "\n")
        return response

    @app.get("/flights/{flight_number}", operation_id="get_flight_status",
             summary="One Nexa Air flight's route, scheduled times (UTC), status and delay on a date")
    def flight(flight_number: int = PathParam(description="The flight number, for example 297"),
               date: str = Query(description="Scheduled departure date, YYYY-MM-DD")):
        fault("flight")
        r = lookups.get_flight_status(flight_number, date)
        if "error" in r:
            raise HTTPException(404, r["error"])
        return r

    @app.get("/flights", operation_id="find_flights",
             summary="Nexa Air flights between two airports on a date, with status (times in UTC)")
    def flights(origin: str = Query(description="Departure airport code, for example MCI"),
                destination: str = Query(description="Arrival airport code, for example CMH"),
                date: str = Query(description="Scheduled departure date, YYYY-MM-DD")):
        fault("flights")
        rows = lookups._rows("""SELECT flight_number, origin, destination, sched_dep_utc, sched_arr_utc, status
                                FROM m_flights WHERE origin = ? AND destination = ? AND flight_date = ?
                                ORDER BY sched_dep_utc""", [origin.upper(), destination.upper(), date])
        return {"from": origin.upper(), "to": destination.upper(), "date": date,
                "flights": [{"flight": f"Nexa Air {r['flight_number']}",
                             "departs_utc": lookups._iso(r["sched_dep_utc"]),
                             "arrives_utc": lookups._iso(r["sched_arr_utc"]), "status": r["status"]} for r in rows]}

    @app.get("/bookings/{booking_reference}", operation_id="get_booking",
             summary="A booking's flights, cabin and status; needs the traveler's last name")
    def booking(booking_reference: str = REF, last_name: str = LAST):
        fault("booking")
        r = lookups.get_booking(booking_reference, last_name)
        if "error" in r:
            raise HTTPException(404, r["error"])
        return r

    @app.get("/bookings/{booking_reference}/options", operation_id="get_booking_options",
             summary="Up to five alternatives with open seats for the booking's canceled flight, "
                     "earliest arrival first")
    def options(booking_reference: str = REF, last_name: str = LAST):
        fault("options")
        r = lookups.get_rebooking_options(booking_reference, last_name)
        if "error" in r:
            raise HTTPException(404, r["error"])
        return r

    @app.get("/bookings/{booking_reference}/refund", operation_id="get_refund_quote",
             summary="The refund in US dollars if the traveler declines a new flight for a canceled one, and who "
                     "must approve it; needs the traveler's last name")
    def refund_quote(booking_reference: str = REF, last_name: str = LAST):
        """The unused part of the ticket (Refund Policy, "We cancel your flight"): the canceled flight and every
        flight after it; the whole trip when the canceled flight was the onward leg of a connection. The data keeps
        one price per booking, so the fare and bag fees are shared equally across its flights."""
        fault("quote")
        b = lookups.get_booking(booking_reference, last_name)
        if "error" in b:
            raise HTTPException(404, b["error"])
        segs = b["segments"]
        first = next((i for i, s in enumerate(segs) if s["status"] == "canceled"), None)
        if first is None:
            raise HTTPException(409, "no canceled flight on this booking: a refund by choice depends on the fare "
                                     "brand (Refund Policy)")
        connection = first > 0 and segs[first - 1]["to"] == segs[first]["from"] \
            and segs[first - 1]["date"] == segs[first]["date"]
        unused = segs if connection else segs[first:]
        fare, bags = lookups._rows("SELECT fare_usd, bag_fees_usd FROM m_bookings WHERE pnr = ?",
                                   [booking_reference])[0].values()
        amount = round((fare + bags) * len(unused) / len(segs), 2)
        role = next(r for r, limit in REFUND_LIMITS.items() if amount <= limit)
        return {"booking": b["booking"], "fare": b["fare"], "canceled": segs[first]["flight"],
                "refunded_flights": [s["flight"] for s in unused], "refund_usd": amount, "approver_role": role,
                "basis": "the unused part of the ticket: the canceled flight and every flight after it (the whole "
                         "trip after a missed connection), fare and bag fees shared equally across the booking's "
                         "flights"}

    @app.post("/approvals", operation_id="request_approval", status_code=201,
              summary="Ask a person to approve a rebooking, refund or voucher; returns a pending approval")
    def request_approval(body: ApprovalRequest):
        aid = new_id("AP", len(state["approvals"]) + 1, body.booking_reference, body.action)
        state["approvals"][aid] = {"approval_id": aid, "status": "pending", **body.model_dump(),
                                   "requested_at_utc": lookups._iso(lookups.CLOCK)}
        return state["approvals"][aid]

    @app.get("/approvals/{approval_id}", operation_id="get_approval", summary="An approval's status")
    def get_approval(approval_id: str):
        if approval_id not in state["approvals"]:
            raise HTTPException(404, "no such approval")
        return state["approvals"][approval_id]

    @app.post("/approvals/{approval_id}", operation_id="decide_approval",
              summary="A person approves or refuses (never the identity that asked)")
    def decide(approval_id: str, body: ApprovalDecision):
        a = state["approvals"].get(approval_id)
        if a is None:
            raise HTTPException(404, "no such approval")
        if a["status"] != "pending":
            raise HTTPException(409, f"already {a['status']}")
        if body.approver == a["requested_by"]:
            raise HTTPException(403, "no one approves their own proposal")
        limits = GOODWILL_LIMITS if a["action"] == "voucher" else REFUND_LIMITS
        if body.decision == "approved" and a["amount_usd"] > limits.get(body.approver_role, -1):
            raise HTTPException(403, f"${a['amount_usd']:,.2f} is above the {body.approver_role.replace('_', ' ')} limit")
        a.update(status=body.decision, approver=body.approver, approver_role=body.approver_role,
                 decided_at_utc=lookups._iso(lookups.CLOCK))
        return a

    def approved(approval_id, action, ref):
        a = state["approvals"].get(approval_id or "")
        return a and a["status"] == "approved" and a["action"] == action and a["booking_reference"] == ref

    @app.post("/bookings/{booking_reference}/rebook", operation_id="rebook_booking",
              summary="Rebooks onto one of the options; refused without an approved approval_id")
    def rebook(body: RebookRequest, booking_reference: str = REF, idempotency_key: str | None = Header(None)):
        if idempotency_key and idempotency_key in state["idempotency"]:
            return state["idempotency"][idempotency_key]
        fault("rebook")
        if not approved(body.approval_id, "rebook", booking_reference):
            raise HTTPException(403, "a rebooking needs an approved approval_id from a person")
        offered = lookups.get_rebooking_options(booking_reference, body.last_name).get("options", [])
        if not any(o["flights"] == body.flights and o["departs_utc"] == body.departs_utc for o in offered):
            raise HTTPException(409, "that option is not available")
        rid = new_id("RB", booking_reference, body.approval_id)
        result = {"rebooking_id": rid, "booking": booking_reference, "flights": body.flights,
                  "departs_utc": body.departs_utc, "approval_id": body.approval_id, "status": "rebooked"}
        state["rebookings"][rid] = result
        if idempotency_key:
            state["idempotency"][idempotency_key] = result
        return result

    @app.post("/refunds", operation_id="create_refund", status_code=201,
              summary="Records a refund; refused without an approved approval_id")
    def refund(body: RefundRequest, idempotency_key: str | None = Header(None)):
        if idempotency_key and idempotency_key in state["idempotency"]:
            return state["idempotency"][idempotency_key]
        fault("refund")
        if not approved(body.approval_id, "refund", body.booking_reference):
            raise HTTPException(403, "a refund needs an approved approval_id from a person")
        if abs(state["approvals"][body.approval_id]["amount_usd"] - body.amount_usd) > 0.005:
            raise HTTPException(409, "the amount differs from the approved amount")
        fid = new_id("RF", body.booking_reference, body.approval_id)
        state["refunds"][fid] = {"refund_id": fid, **body.model_dump(), "status": "recorded"}
        if idempotency_key:
            state["idempotency"][idempotency_key] = state["refunds"][fid]
        return state["refunds"][fid]

    @app.post("/vouchers", operation_id="issue_voucher", status_code=201,
              summary="Issues a goodwill voucher; refused without an approved approval_id")
    def voucher(body: VoucherRequest, idempotency_key: str | None = Header(None)):
        if idempotency_key and idempotency_key in state["idempotency"]:
            return state["idempotency"][idempotency_key]
        fault("voucher")
        if not approved(body.approval_id, "voucher", body.booking_reference):
            raise HTTPException(403, "a voucher needs an approved approval_id from a person")
        if abs(state["approvals"][body.approval_id]["amount_usd"] - body.amount_usd) > 0.005:
            raise HTTPException(409, "the amount differs from the approved amount")
        vid = new_id("VO", body.booking_reference, body.approval_id)
        state["vouchers"][vid] = {"voucher_id": vid, **body.model_dump(), "status": "issued"}
        if idempotency_key:
            state["idempotency"][idempotency_key] = state["vouchers"][vid]
        return state["vouchers"][vid]

    @app.get("/refunds/{refund_id}", operation_id="get_refund", summary="A refund's record")
    def get_refund(refund_id: str):
        if refund_id not in state["refunds"]:
            raise HTTPException(404, "no such refund")
        return state["refunds"][refund_id]

    @app.get("/baggage/reports/{report_id}", operation_id="get_bag_report", summary="A mishandled-bag report")
    def bag_report(report_id: str):
        r = lookups._rows("SELECT report_id, pnr, bag_tag, kind, filed_at, delivered_at FROM bag_reports "
                          "WHERE report_id = ?", [report_id])
        if not r:
            raise HTTPException(404, "no such report")
        x = r[0]
        return {"report": x["report_id"], "booking": x["pnr"], "bag_tag": x["bag_tag"], "kind": x["kind"],
                "filed_utc": lookups._iso(x["filed_at"]), "delivered_utc": lookups._iso(x["delivered_at"])}

    @app.get("/health", include_in_schema=False)
    def health():
        return {"status": "ok", "clock_utc": lookups._iso(lookups.CLOCK), "faults": faults}

    @app.exception_handler(HTTPException)
    async def problem(request, exc):
        return JSONResponse({"error": exc.detail, "status": exc.status_code}, exc.status_code, headers=exc.headers)

    app.state.data = state
    return app
