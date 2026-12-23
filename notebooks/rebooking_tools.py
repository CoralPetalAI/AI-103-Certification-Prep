"""Lesson 4.4: the three functions the rebooking flow can call, over Nexa Air's generated data.

They answer the way the storm replay saw the world at the replay clock (22 Dec 2026, 08:00 in Kansas City = 14:00
UTC): open seats are the inventory's last count at or before the clock. One simplification: a flight's status is the
day's recorded outcome (operated, canceled or diverted), not a live status. In Module 5 the same functions answer
behind the mock booking API, so keep this file and its name. lesson_4_4_rebooking_flow.py loads it. Lab 4.4 in
Resources/ shows you how to add a function of your own.
"""
import sys
import threading
from datetime import datetime, timezone

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

CLOCK = datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc)
HUBS = ("MCI", "CMH", "RDU")  # the two hubs and the gateway: where a connection can be made


_CON = None
_LOCK = threading.Lock()  # the mock API (Module 5) answers requests on several threads: one query at a time


def _db():
    """One connection, with the storm month's tables loaded into memory once (the lookups then take milliseconds)."""
    global _CON
    if _CON is None:
        _CON = connect()
        _CON.execute("CREATE TEMP TABLE m_flights AS SELECT * FROM flights WHERE flight_date BETWEEN '2026-11-01' AND '2027-01-03'")
        for table in ("bookings", "travelers", "booking_segments", "seat_inventory"):
            _CON.execute(f"CREATE TEMP TABLE m_{table} AS SELECT * FROM {table}")
    return _CON


def _rows(sql, params):
    with _LOCK:  # one shared connection: two look-ups at once must not interleave on it
        cur = _db().execute(sql, params)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def _iso(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ") if t else None


def get_flight_status(flight_number: int, date: str) -> dict:
    """One flight's route, scheduled times (UTC), status and delay."""
    r = _rows("""SELECT flight_number, flight_date, origin, destination, sched_dep_utc, sched_arr_utc, status,
                 delay_minutes, delay_cause FROM m_flights WHERE flight_number = ? AND flight_date = ?""",
              [flight_number, date])
    if not r:
        return {"error": f"no Nexa Air {flight_number} on {date}"}
    f = r[0]
    return {"flight": f"Nexa Air {f['flight_number']}", "date": str(f["flight_date"]), "from": f["origin"],
            "to": f["destination"], "departs_utc": _iso(f["sched_dep_utc"]), "arrives_utc": _iso(f["sched_arr_utc"]),
            "status": f["status"], "delay_minutes": f["delay_minutes"], "delay_cause": f["delay_cause"]}


def get_booking(booking_reference: str, last_name: str) -> dict:
    """A booking's segments, only when the last name matches the traveler on it."""
    r = _rows("""SELECT b.pnr, b.fare_brand, t.last_name, s.segment_no, s.cabin, f.flight_number, f.flight_date,
                 f.origin, f.destination, f.sched_dep_utc, f.status
                 FROM m_bookings b JOIN m_travelers t USING (traveler_id) JOIN m_booking_segments s USING (pnr)
                 JOIN m_flights f USING (flight_id) WHERE b.pnr = ? ORDER BY s.segment_no""", [booking_reference])
    if not r or r[0]["last_name"].lower() != last_name.strip().lower():
        return {"error": "no booking with that reference and last name"}
    return {"booking": r[0]["pnr"], "fare": r[0]["fare_brand"],
            "segments": [{"segment": x["segment_no"], "flight": f"Nexa Air {x['flight_number']}",
                          "date": str(x["flight_date"]), "from": x["origin"], "to": x["destination"],
                          "departs_utc": _iso(x["sched_dep_utc"]), "cabin": x["cabin"], "status": x["status"]}
                         for x in r]}


OPEN = """SELECT open_seats FROM m_seat_inventory WHERE flight_id = ? AND cabin = ? AND as_of_utc <= ?
          ORDER BY as_of_utc DESC LIMIT 1"""
FLIGHTS = """SELECT flight_id, flight_number, origin, destination, sched_dep_utc, sched_arr_utc, status FROM m_flights
             WHERE origin = ? AND destination = ? AND sched_dep_utc > ? AND sched_dep_utc <= ? AND status <> 'canceled'
             ORDER BY sched_dep_utc"""


def _open(flight_id, cabin):
    r = _rows(OPEN, [flight_id, cabin, CLOCK])
    return r[0]["open_seats"] if r else 0


def get_rebooking_options(booking_reference: str, last_name: str, max_hours: int = 72) -> dict:
    """Alternatives for the booking's canceled segment with open seats in its cabin at the clock: the same route,
    or a connection through a hub (45 minutes to 4 hours between flights), up to five, earliest arrival first."""
    b = get_booking(booking_reference, last_name)
    if "error" in b:
        return b
    seg = next((s for s in b["segments"] if s["status"] == "canceled"), None)
    if seg is None:
        return {"error": "no canceled segment on this booking"}
    o, d, cabin = seg["from"], seg["to"], seg["cabin"]
    until = CLOCK.timestamp() + max_hours * 3600
    end = datetime.fromtimestamp(until, timezone.utc)
    options = []
    for f in _rows(FLIGHTS, [o, d, CLOCK, end]):
        if _open(f["flight_id"], cabin) > 0:
            options.append({"flights": [f"Nexa Air {f['flight_number']}"], "via": None,
                            "departs_utc": _iso(f["sched_dep_utc"]), "arrives_utc": _iso(f["sched_arr_utc"])})
    for via in HUBS:
        if via in (o, d):
            continue
        for f1 in _rows(FLIGHTS, [o, via, CLOCK, end]):
            if _open(f1["flight_id"], cabin) <= 0:
                continue
            lo = f1["sched_arr_utc"].timestamp() + 45 * 60
            hi = f1["sched_arr_utc"].timestamp() + 240 * 60
            for f2 in _rows(FLIGHTS, [via, d, datetime.fromtimestamp(lo, timezone.utc), datetime.fromtimestamp(hi, timezone.utc)]):
                if _open(f2["flight_id"], cabin) > 0:
                    options.append({"flights": [f"Nexa Air {f1['flight_number']}", f"Nexa Air {f2['flight_number']}"],
                                    "via": via, "departs_utc": _iso(f1["sched_dep_utc"]),
                                    "arrives_utc": _iso(f2["sched_arr_utc"])})
    options.sort(key=lambda x: (x["arrives_utc"], x["departs_utc"]))
    return {"booking": b["booking"], "canceled": f"{seg['flight']} on {seg['date']}", "from": o, "to": d,
            "cabin": cabin, "as_of_utc": _iso(CLOCK), "options": options[:5], "found": len(options)}


TOOLS = {f.__name__: f for f in (get_flight_status, get_booking, get_rebooking_options)}
