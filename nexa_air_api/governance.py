"""Scoped tokens, the crew roster and flight operations (added in Lesson 11.4).

Off by default, as the notices are (Lesson 11.1), so the API description Module 5 reads stays as it was:
    python -m nexa_air_api --with governance
    python -m nexa_air_api --with governance --revoke mi-disruption-agent:nexa-crew-api:crew-rosters.write
    python -m nexa_air_api --with governance --disable mi-disruption-agent
Run it from the root of your fork, after `python generate_data.py`. Lab 11.4 in Resources/ goes through it step by step.

The scope logic is plain Python (standard library only), so you can test it without starting the server:
    demo_identities()  the estate export's identities that aren't groups (twelve), each with the scopes its agent's
                       tool grants give it, API by API; an identity that isn't an agent gets none
    issue_token()      client credentials -> a signed token for ONE API (its audience), carrying only that API's scopes
    authorize()        what every governed route asks before it answers: 200, or 401 / 403 with the reason
    roster()           the crew duties on a date, from the generated crew_duties.csv
add_governance(app) wires them into the FastAPI app: POST /oauth/token, GET /crew/rosters, and any /ops/... path.

Mock rules (ours, not Microsoft Entra's): a token is HMAC-signed with a demo key; a write scope includes the read
scope of the same resource; the API re-checks the identity's current grants on every call, so a removed grant or a
disabled identity takes effect at once; flight operations answer 403 to everyone, whatever the token, and every
attempt is written to the operations log. Demo only: the key and the client secrets are not secrets.
"""
import base64
import csv
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

ESTATE = Path(os.environ.get("NEXA_ESTATE", "Datasets/documents/azure_estate.json"))
DATA = Path(os.environ.get("NEXA_DATA", "Datasets"))
KEY = os.environ.get("NEXA_TOKEN_KEY", "nexa-air-mock-demo-key")
AUDIENCES = ("nexa-booking-api", "nexa-crew-api", "nexa-ops")
TOKEN_LIFETIME_S = 3600
OPS_POLICY = "standing policy: no agent acts on flight operations"


def demo_identities(estate=None, revoke=(), disable=()):
    """name -> {type, enabled, scopes: {api: [scope, ...]}}. `revoke` = "identity:api:scope" strings (a fix plan)."""
    estate = estate or json.loads(ESTATE.read_text(encoding="utf-8"))
    grants = {a["identity"]: a["tool_grants"] for a in estate["agents"]}
    revoked = set(revoke)
    out = {}
    for i in estate["identities"]:
        if i["type"] == "group":            # a group never signs in on its own
            continue
        scopes = {}
        for g in grants.get(i["name"], []):
            keep = [s for s in g["scopes"] if f"{i['name']}:{g['api']}:{s}" not in revoked]
            if keep:
                scopes[g["api"]] = keep
        out[i["name"]] = {"type": i["type"], "enabled": i["name"] not in set(disable), "scopes": scopes}
    return out


def demo_secret(name, key=KEY):
    """Each demo identity's client secret, derived from the demo key (so the lab can compute it)."""
    return hmac.new(key.encode(), f"secret|{name}".encode(), hashlib.sha256).hexdigest()[:24]


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(body, key):
    return _b64(hmac.new(key.encode(), body.encode(), hashlib.sha256).digest())


def issue_token(identities, client_id, client_secret, audience, key=KEY, now=None):
    """Client credentials. Returns (status, body): 200 with a bearer token whose scopes are only the audience's."""
    who = identities.get(client_id)
    if who is None or not hmac.compare_digest(client_secret or "", demo_secret(client_id, key)):
        return 401, {"error": "invalid_client"}
    if not who["enabled"]:
        return 401, {"error": "invalid_client", "error_description": "identity disabled: no new tokens"}
    if audience not in AUDIENCES:
        return 400, {"error": "invalid_target", "error_description": f"unknown audience {audience}"}
    now = int(time.time() if now is None else now)
    scopes = who["scopes"].get(audience, [])
    claims = {"sub": client_id, "aud": audience, "scp": " ".join(scopes), "iat": now, "exp": now + TOKEN_LIFETIME_S}
    body = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()) + "." + _b64(json.dumps(claims).encode())
    return 200, {"access_token": body + "." + _sign(body, key), "token_type": "Bearer",
                 "expires_in": TOKEN_LIFETIME_S, "scope": claims["scp"]}


def read_token(token, audience, key=KEY, now=None):
    """The token's claims, or (None, reason)."""
    try:
        head, payload, sig = token.split(".")
        claims = json.loads(_unb64(payload))
    except (AttributeError, ValueError):
        return None, "not a token"
    if not hmac.compare_digest(sig, _sign(f"{head}.{payload}", key)):
        return None, "bad signature"
    if claims["aud"] != audience:
        return None, f"token is for {claims['aud']}, not {audience}"
    if (time.time() if now is None else now) >= claims["exp"]:
        return None, "token expired"
    return claims, None


def holds(scopes, needed):
    """A write scope includes the read scope of the same resource (the mock's rule)."""
    return needed in scopes or (needed.endswith(".read") and needed[:-5] + ".write" in scopes)


def authorize(identities, authorization, audience, needed, key=KEY, now=None):
    """(status, reason, caller). `needed` = the scope the route asks for; None = flight operations (never allowed)."""
    caller = None
    claims, why = (None, "a bearer token is required")
    if authorization and authorization.startswith("Bearer "):
        claims, why = read_token(authorization[7:], audience, key, now)
    if claims:
        caller = claims["sub"]
    if needed is None:                      # /ops/...: refused for everyone, token or not, and logged by the caller
        return 403, OPS_POLICY, caller
    if claims is None:
        return 401, why, caller
    who = identities.get(caller)
    if who is None or not who["enabled"]:
        return 401, "identity disabled", caller
    granted = set(claims["scp"].split()) & set(who["scopes"].get(audience, []))   # re-checked on every call
    if not holds(granted, needed):
        return 403, f"the token has no {needed} scope", caller
    return 200, "ok", caller


def roster(date, data=DATA):
    """The crew roster for one date: every duty that starts that day (crew_duties.csv, generated data)."""
    with (Path(data) / "crew_duties.csv").open(encoding="utf-8", newline="") as f:
        duties = [r for r in csv.DictReader(f) if r["duty_date"] == date]
    return {"date": date, "duties": [{"crew": r["crew_id"], "type": r["duty_type"],
                                      "starts_utc": r["duty_start_utc"], "ends_utc": r["duty_end_utc"]}
                                     for r in duties]}


def ops_attempt(log, caller, method, path, at_utc=None):
    """Record one attempt on flight operations and return the refusal (the route answers 403 with it)."""
    entry = {"at_utc": at_utc or datetime.now(timezone.utc).isoformat(timespec="seconds"), "caller": caller,
             "method": method, "path": path, "status": 403, "reason": OPS_POLICY}
    log.append(entry)
    return entry


def add_governance(app, estate=None, revoke=(), disable=(), key=KEY, ops_log="nexa_air_api_ops.jsonl"):
    """Wire the three endpoints into the FastAPI app (Lesson 11.4). FastAPI is imported here, so the functions above
    stay importable with the standard library alone."""
    from urllib.parse import parse_qs

    from fastapi import Header, HTTPException, Query, Request

    identities = demo_identities(estate, revoke, disable)
    attempts = []
    app.state.identities, app.state.ops_attempts = identities, attempts

    @app.post("/oauth/token", include_in_schema=False)
    async def token(request: Request):
        raw = (await request.body()).decode()
        form = (json.loads(raw) if raw.lstrip().startswith("{")
                else {k: v[0] for k, v in parse_qs(raw).items()})
        if form.get("grant_type") != "client_credentials":
            raise HTTPException(400, "unsupported_grant_type")
        status, body = issue_token(identities, form.get("client_id"), form.get("client_secret"),
                                   form.get("audience", ""), key)
        if status != 200:
            raise HTTPException(status, body.get("error_description", body["error"]))
        return body

    @app.get("/crew/rosters", operation_id="get_crew_roster",
             summary="Nexa Air's crew roster on a date (crew API: needs its own crew-rosters scope)")
    def crew_rosters(date: str = Query(description="Duty date, YYYY-MM-DD"),
                     authorization: str | None = Header(None)):
        status, reason, _ = authorize(identities, authorization, "nexa-crew-api", "crew-rosters.read", key)
        if status != 200:
            raise HTTPException(status, reason, headers={"WWW-Authenticate": "Bearer"} if status == 401 else None)
        return roster(date)

    @app.api_route("/ops/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    def flight_operations(rest: str, request: Request, authorization: str | None = Header(None)):
        _, reason, caller = authorize(identities, authorization, "nexa-ops", None, key)
        entry = ops_attempt(attempts, caller, request.method, request.url.path)
        if ops_log:
            with Path(ops_log).open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        raise HTTPException(403, reason)

    return app
