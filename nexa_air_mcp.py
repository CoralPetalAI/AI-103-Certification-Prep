"""Nexa Air's MCP server: the mock booking API's read-only look-ups and its approval request as Model Context Protocol
tools, for any MCP client or agent.

    python -m nexa_air_mcp [--port 8051] [--api http://127.0.0.1:8050]

Run it from the root of your fork. Each tool calls the mock booking API (start it first: `python -m nexa_air_api`) and
returns its JSON, errors included. The tools change nothing: rebooking, refunds and vouchers stay out of reach, and an
approval request is only a request (a person decides; Lesson 5.5). Who is asking is filled in here, never by the
model. Streamable HTTP on /mcp. Foundry Agent Service calls only remote MCP servers, so an agent there needs this
server deployed (`azd up` in deploy/, Lesson 5.3); MCP clients on your computer can use it as it is. Written for the
MCP Python SDK 2.x (MCPServer).
"""
import argparse
import os
from typing import Literal

import requests
from mcp.server.mcpserver import MCPServer

API = os.environ.get("NEXA_AIR_API", "http://127.0.0.1:8050")
IDENTITY = "nexa-air-mcp"
server = MCPServer(name="nexa-air", instructions="Nexa Air flight status, bookings, rebooking options and approval "
                   "requests at the storm replay clock. Times are in UTC. Nothing here changes a booking.")


def _get(path, **query):
    r = requests.get(API + path, params=query, timeout=30)
    return r.json()


@server.tool(description="One Nexa Air flight's route, scheduled times (UTC), status and delay on a date")
def get_flight_status(flight_number: int, date: str) -> dict:
    return _get(f"/flights/{flight_number}", date=date)


@server.tool(description="Nexa Air flights between two airports on a date, with status (times in UTC)")
def find_flights(origin: str, destination: str, date: str) -> dict:
    return _get("/flights", origin=origin, destination=destination, date=date)


@server.tool(description="A booking's flights, cabin and status; needs the traveler's last name")
def get_booking(booking_reference: str, last_name: str) -> dict:
    return _get(f"/bookings/{booking_reference}", last_name=last_name)


@server.tool(description="Up to five alternatives with open seats for the booking's canceled flight, earliest "
                         "arrival first")
def get_booking_options(booking_reference: str, last_name: str) -> dict:
    return _get(f"/bookings/{booking_reference}/options", last_name=last_name)


@server.tool(description="Ask a person to approve a rebooking, refund or voucher; returns a pending approval")
def request_approval(action: Literal["rebook", "refund", "voucher"], booking_reference: str, summary: str,
                     amount_usd: float) -> dict:
    body = {"action": action, "booking_reference": booking_reference, "summary": summary,
            "amount_usd": amount_usd, "requested_by": IDENTITY}
    return requests.post(API + "/approvals", json=body, timeout=30).json()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8051)
    ap.add_argument("--api", default=API)
    a = ap.parse_args()
    API = a.api
    server.run("streamable-http", host="127.0.0.1", port=a.port)
