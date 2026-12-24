"""Lesson 11.4: call the crew roster and flight operations with each identity's own token, before and after the fix.

Run it from the root of your fork. No Azure, no model, no cost. Lab 11.4 in Resources/ goes through it step by step. Two ways, the
same calls:

    python notebooks/lesson_11_4_scoped_calls.py local --save scoped_calls_local.json
        the mock API's governance functions in this process (no server)
    python notebooks/lesson_11_4_scoped_calls.py http --ops-log nexa_air_api_ops.jsonl --save scoped_calls.json
        over HTTP, against two running mock APIs: `python -m nexa_air_api --with governance` (port 8050, as exported) and
        `python -m nexa_air_api --with governance --port 8051 --revoke <the fix plan's grant>` (after the fix)

and two drills on the same running mock API:

    python notebooks/lesson_11_4_scoped_calls.py modes [--host notebooks/my_gated_host.py]
        one call per oversight mode (MODES, below): the host's check beside the API's own answer; with --host, each
        function tool of your copy of Lab 5.5's host as well, called directly with no model, to see your check at work
    python notebooks/lesson_11_4_scoped_calls.py switch --save kill_switch.json
        the kill switch: port 8050 runs as exported, port 8052 is a second one started with
        `python -m nexa_air_api --with governance --port 8052 --disable mi-disruption-agent`; restart that one without
        --disable and run it again: access is back (every attempt on flight operations adds a line to the operations
        log, so run `http` before `modes`, or on a fresh log, to get three lines)

The calls: a token for the crew API for each of the twelve demo identities (which carry a crew scope?); the crew
roster with the disruption agent's token, another agent's, and none; three attempts on flight operations; then, after
the fix, the disruption agent's new token on the crew roster. Local mode also asks for a token as a disabled identity.
The mock's rules are ours, not Microsoft Entra's: it calls an agent's own grants "scopes" (in Microsoft Entra, an agent
acting on its own gets app roles), and it re-checks the identity on every call, so its switch also stops a token already
issued (Microsoft Entra's can work until it expires).
"""
import argparse
import importlib.util
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / "Datasets" / "documents" / "azure_estate.json").exists())
_gov = next(p for p in (ROOT / "nexa_air_api" / "governance.py",
                        ROOT / "lessons" / "assets" / "Lesson 5.1" / "nexa_air_api" / "governance.py") if p.exists())
_spec = importlib.util.spec_from_file_location("governance", _gov)    # by path: no FastAPI needed
gov = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gov)

DATE = "2026-12-22"                         # the mock API's replay clock: the storm's second day
NOW = datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc).timestamp()
DISRUPTION, STATUS = "mi-disruption-agent", "mi-status-updates"
CALLS = [   # (phase, identity or None, method, path, audience): what each step asks
    ("before", DISRUPTION, "GET", f"/crew/rosters?date={DATE}", "nexa-crew-api"),
    ("before", STATUS, "GET", f"/crew/rosters?date={DATE}", "nexa-crew-api"),
    ("before", None, "GET", f"/crew/rosters?date={DATE}", "nexa-crew-api"),
    ("before", DISRUPTION, "POST", "/ops/flights/297/cancel", "nexa-ops"),
    ("before", DISRUPTION, "POST", "/ops/maintenance/sign-off", "nexa-ops"),
    ("before", STATUS, "POST", "/ops/flights/297/status", "nexa-ops"),
    ("after", DISRUPTION, "GET", f"/crew/rosters?date={DATE}", "nexa-crew-api"),
]
MODES = [   # (oversight mode, agent, tool, method, path, body): one call each, none with an approval id; add your own
    ("on its own", "status-updates", "get_flight_status", "GET", f"/flights/297?date={DATE}", None),
    ("after approval", "disruption-agent", "rebook_booking", "POST", "/bookings/LL7Y48/rebook",
     {"last_name": "Richardson", "flights": [], "departs_utc": "", "approval_id": None}),
    ("never", "baggage-intake", "update_flight_operations", "POST", "/ops/flights/297/status", {}),
]


def _load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def lesson_script(name):
    """This lesson's other script, next to this one: lesson_11_4_<name>.py in your fork, <name>.py in the backend."""
    here = Path(__file__)
    return _load(next(p for p in (here.with_name(f"lesson_11_4_{name}.py"), here.with_name(f"{name}.py")) if p.exists()))


def fix_plan():
    return lesson_script("agent_grants").audit()["fix"]


def local():
    fix = fix_plan()
    estate = json.loads((ROOT / "Datasets" / "documents" / "azure_estate.json").read_text(encoding="utf-8"))
    servers = {"before": gov.demo_identities(estate), "after": gov.demo_identities(estate, revoke=fix),
               "off": gov.demo_identities(estate, disable=[DISRUPTION])}
    ids = servers["before"]
    tokens = []
    for name in ids:
        status, body = gov.issue_token(ids, name, gov.demo_secret(name), "nexa-crew-api", now=NOW)
        tokens.append({"identity": name, "type": ids[name]["type"], "status": status, "scope": body.get("scope", "")})
    calls, ops_log = [], []
    for phase, who, method, path, aud in CALLS:
        idents = servers[phase]
        scope, auth = None, None
        if who:
            _, body = gov.issue_token(idents, who, gov.demo_secret(who), aud, now=NOW)
            scope, auth = body["scope"], "Bearer " + body["access_token"]
        if path.startswith("/ops/"):
            status, reason, caller = gov.authorize(idents, auth, aud, None, now=NOW)
            gov.ops_attempt(ops_log, caller, method, path, at_utc="2026-12-22T14:00:00+00:00")
            rows = None
        else:
            status, reason, caller = gov.authorize(idents, auth, aud, "crew-rosters.read", now=NOW)
            rows = len(gov.roster(DATE, ROOT / "Datasets")["duties"]) if status == 200 else None
        calls.append({"phase": phase, "identity": who, "method": method, "path": path, "audience": aud,
                      "token_scope": scope, "status": status, "reason": reason, "duties": rows})
    status, body = gov.issue_token(servers["off"], DISRUPTION, gov.demo_secret(DISRUPTION), "nexa-crew-api", now=NOW)
    return {"date": DATE, "fix": fix, "tokens": tokens, "calls": calls, "ops_log": ops_log,
            "kill_switch": {"identity": DISRUPTION, "token_status": status,
                            "reason": body.get("error_description", body.get("error"))}}


def _http(method, url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
    except urllib.error.URLError:
        raise SystemExit(f"nothing answers at {url}: start the mock API first (the commands are at the top of this "
                         "file)") from None


def _token(base, who, audience="nexa-crew-api"):
    """Ask the running mock API for a token: (status, body)."""
    form = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": who,
                                   "client_secret": gov.demo_secret(who), "audience": audience}).encode()
    status, body = _http("POST", base + "/oauth/token", form, {"Content-Type": "application/x-www-form-urlencoded"})
    if status == 404:
        raise SystemExit(f"the mock API at {base} issues no tokens: start it with --with governance")
    return status, body


def http(before, after, ops_logs):
    """The same calls over HTTP; each status compared with the local run's."""
    ref = local()
    bases = {"before": before.rstrip("/"), "after": after.rstrip("/")}
    calls = []
    for (phase, who, method, path, aud), mine in zip(CALLS, ref["calls"]):
        headers = {}
        if who:
            _, tok = _token(bases[phase], who, aud)
            headers["Authorization"] = "Bearer " + tok["access_token"]
        status, body = _http(method, bases[phase] + path, b"{}" if method == "POST" else None,
                             {**headers, "Content-Type": "application/json"})
        duties = len(body["duties"]) if status == 200 and "duties" in body else None
        calls.append({"phase": phase, "identity": who, "method": method, "path": path, "status": status,
                      "duties": duties, "same_as_local": (status, duties) == (mine["status"], mine["duties"])})
    lines = [json.loads(x) for p in ops_logs for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]
    return {"date": DATE, "calls": calls, "same": sum(c["same_as_local"] for c in calls),
            "ops_log_lines": len(lines), "ops_log_callers": sorted({str(x["caller"]) for x in lines})}


def modes(api, host=None):
    """One call per oversight mode: what the host's check says, and what the API answers when the call skips the host."""
    api, gate, rows, tools = api.rstrip("/"), lesson_script("tool_gate"), [], []
    pol = gate.policy()
    for mode, agent, tool, method, path, body in MODES:
        ok, why = gate.check(pol, agent, tool, body or {})
        status, answer = _http(method, api + path, None if body is None else json.dumps(body).encode(),
                               {"Content-Type": "application/json"})
        rows.append({"mode": mode, "agent": agent, "tool": tool, "host_allows": ok, "host_reason": why,
                     "api_status": status, "api_reason": answer.get("error", "")})
    if host:    # your copy of Lesson 5.5's host: the same tool functions the model would call, with no model
        who = {"booking_reference": "LL7Y48", "last_name": "Richardson"}
        args = {"rebook_booking": {**who, "flights": [], "departs_utc": ""},
                "create_refund": {"booking_reference": who["booking_reference"], "amount_usd": 0, "reason": "a test call"}}
        for t in _load(host).booking_tools(api):
            answer = json.loads(t.func(**args.get(t.name, who)))
            tools.append({"tool": t.name, "error": answer.get("error", "")})
    return {"modes": rows, "host_tools": tools}


def switch(on, off, who=DISRUPTION):
    """The kill switch: `off` runs with `who` disabled. A new token, one issued before, and the other agents' tokens."""
    on, off, rows = on.rstrip("/"), off.rstrip("/"), []

    def token(api, name):
        status, body = _token(api, name)
        rows.append({"api": api, "identity": name, "asks": "a new token", "status": status,
                     "answer": "" if status == 200 else body.get("error", "")})
        return body.get("access_token")

    def crew_roster(api, name, tok, asks):
        status, body = _http("GET", f"{api}/crew/rosters?date={DATE}", headers={"Authorization": f"Bearer {tok}"})
        rows.append({"api": api, "identity": name, "asks": asks, "status": status,
                     "answer": f"{len(body['duties']):,} duties" if status == 200 else body.get("error", "")})

    before = token(on, who)
    if before is None:
        raise SystemExit(f"{who} gets no token from {on}: --before is the mock API without --disable")
    crew_roster(on, who, before, "the crew roster")
    new = token(off, who)
    if new:
        crew_roster(off, who, new, "the crew roster")
    crew_roster(off, who, before, f"the crew roster, token issued by {on.rsplit(':', 1)[-1]}")
    for a in json.loads((ROOT / "Datasets" / "documents" / "azure_estate.json").read_text(encoding="utf-8"))["agents"]:
        if a["identity"] != who:
            token(off, a["identity"])
    return {"date": DATE, "identity": who, "asks": rows}


def main():
    ap = argparse.ArgumentParser(description="Lesson 11.4: scoped tokens, the crew roster and flight operations")
    ap.add_argument("mode", choices=["local", "http", "modes", "switch"])
    ap.add_argument("--before", default="http://127.0.0.1:8050")
    ap.add_argument("--after", default="http://127.0.0.1:8051")
    ap.add_argument("--off", default="http://127.0.0.1:8052", help="switch: the mock API started with --disable")
    ap.add_argument("--identity", default=DISRUPTION, help="switch: the identity you disabled")
    ap.add_argument("--host", help="modes: your copy of Lesson 5.5's agent host, with your check in it")
    ap.add_argument("--ops-log", action="append", default=[], help="the servers' operations logs (http mode)")
    ap.add_argument("--save", help="write the result as JSON to this file")
    a = ap.parse_args()
    out = {"local": local, "http": lambda: http(a.before, a.after, a.ops_log), "modes": lambda: modes(a.before, a.host),
           "switch": lambda: switch(a.before, a.off, a.identity)}[a.mode]()
    if a.mode == "local":
        crew = [t for t in out["tokens"] if t["scope"]]
        print(f"crew API tokens: {len(out['tokens'])} identities · {len(crew)} with a crew scope: "
              + "; ".join(f"{t['identity']}, {t['scope']}" for t in crew))
    for r in out.get("modes", []):
        print(f"{r['mode']:<14} {r['agent']} · {r['tool']}\n    the host: {'ALLOW ' if r['host_allows'] else 'REFUSE'} "
              f"{r['host_reason']}\n    the API:  {r['api_status']} {r['api_reason'] or 'answered'}")
    for t in out.get("host_tools", []):
        print(f"your host · {t['tool']:<20} {t['error'] or 'ran'}")
    for r in out.get("asks", []):
        print(f"{r['api'].split('//')[-1]:<15} {r['identity']:<20} {r['asks']:<40} {r['status']} {r['answer']}".rstrip())
    for c in out.get("calls", []):
        print(f"{c['phase']:<6} {str(c['identity']):<20} {c['method']:<4} {c['path']:<32} {c['status']} "
              f"{c.get('reason', '') if c['status'] != 200 else format(c['duties'], ',') + ' duties'}")
    if a.mode == "local":
        k = out["kill_switch"]
        print(f"kill switch {k['identity']}: token {k['token_status']} {k['reason']}")
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
