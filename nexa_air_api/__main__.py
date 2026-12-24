"""Start the mock booking API: python -m nexa_air_api [--clock 2026-12-22T14:00Z] [--faults off|lesson|chaos]
[--port 8050] [--audit nexa_air_api_audit.jsonl] [--with notices] [--with claims]
[--with governance [--revoke IDENTITY:API:SCOPE] [--disable IDENTITY]].
Run it from the root of your fork, after `python generate_data.py`. It keeps this terminal window until Ctrl+C.
notices are the station notices of Lab 11.1, claims is the draft-claim store of Project 3, and governance holds the scoped tokens, the
crew roster and flight operations of Lab 11.4.
"""
import argparse

import uvicorn

from .app import create_app

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--clock", help="what 'now' is, in UTC (default 2026-12-22T14:00Z: 08:00 in Kansas City)")
ap.add_argument("--faults", default="off", choices=["off", "lesson", "chaos"])
ap.add_argument("--port", type=int, default=8050)
ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 inside a container (Lesson 11.1)")
ap.add_argument("--audit", default="nexa_air_api_audit.jsonl")
ap.add_argument("--with", dest="extras", action="append", default=[], choices=["notices", "governance", "claims"],
                help="extra endpoints: notices = the station service notices (Lesson 11.1); governance = scoped "
                     "tokens, the crew roster and flight operations (Lesson 11.4); claims = the draft-claim store (Project 3)")
ap.add_argument("--revoke", action="append", default=[], metavar="IDENTITY:API:SCOPE",
                help="with governance: remove one tool grant from the estate export's (Lesson 11.4)")
ap.add_argument("--disable", action="append", default=[], metavar="IDENTITY",
                help="with governance: disable one identity, so it gets no new tokens (Lesson 11.4)")
a = ap.parse_args()
app = create_app(a.clock, a.faults, a.audit)
if "notices" in a.extras:
    from .notices import add_notices
    add_notices(app)
if "governance" in a.extras:
    from .governance import add_governance
    add_governance(app, revoke=a.revoke, disable=a.disable)
if "claims" in a.extras:
    from .claims import add_claims
    add_claims(app)
uvicorn.run(app, host=a.host, port=a.port, log_level="warning")
