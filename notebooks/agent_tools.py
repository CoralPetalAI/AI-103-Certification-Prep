"""Module 5: turn the mock booking API's OpenAPI description into agent tool schemas, and run the calls an agent asks
for against the API.

tool_schemas() reads the API's /openapi.json and builds one strict function tool per operation the agent may use:
the name is the operation id, the description is the operation's summary, and the parameters are its path, query
and body fields. Fields the model must never choose (who is asking) are filled in by code, not by the model. call()
sends one function call to the API and returns its JSON, errors included, so the agent sees what went wrong.

The scripts of Lessons 5.1 to 5.6 load this file, so keep it and its name. Start the API first, in another terminal:
`python -m nexa_air_api`. Is your API on another address? Put it in the environment variable NEXA_AIR_API.
"""
import json
import os
import time

import requests

API = os.environ.get("NEXA_AIR_API", "http://127.0.0.1:8050")
FILLED_BY_CODE = {"requested_by"}  # the agent's identity comes from code, never from the model


def openapi(api=API):
    return requests.get(f"{api}/openapi.json", timeout=10).json()


def tool_schemas(operations, api=API):
    """One strict function tool per operation id, from the API's OpenAPI description."""
    spec = openapi(api)
    comps = spec.get("components", {}).get("schemas", {})
    tools = []
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            if op.get("operationId") not in operations:
                continue
            props, required = {}, []
            for p in op.get("parameters", []):
                if p["in"] in ("path", "query"):
                    props[p["name"]] = {k: v for k, v in p["schema"].items() if k in ("type", "enum", "description")}
                    if p.get("description"):
                        props[p["name"]]["description"] = p["description"]
                    required.append(p["name"])
            body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
            if body:
                schema = comps[body["$ref"].split("/")[-1]]
                for name, s in schema["properties"].items():
                    if name in FILLED_BY_CODE:
                        continue
                    t = s.get("type") or next((x["type"] for x in s.get("anyOf", []) if x["type"] != "null"), "string")
                    props[name] = {"type": t, **{k: s[k] for k in ("enum", "items", "description") if k in s}}
                    required.append(name)
            tools.append({"type": "function", "name": op["operationId"], "description": op["summary"],
                          "strict": True, "parameters": {"type": "object", "properties": props,
                                                         "required": required, "additionalProperties": False},
                          "_route": (method.upper(), path)})
    order = {name: i for i, name in enumerate(operations)}
    return sorted(tools, key=lambda t: order[t["name"]])


def public(tools):
    """The schemas as the agent sees them (without the route kept for call())."""
    return [{k: v for k, v in t.items() if not k.startswith("_")} for t in tools]


def call(tools, name, arguments, identity, api=API, retries=0, idempotency_key=None, attempts=None):
    """Run one function call against the API; returns (status, JSON). With retries, a 429 or 503 is retried after the
    API's Retry-After (or one second), with the same idempotency key. A list passed as attempts gets one entry per
    try (Lesson 5.5)."""
    tool = next(t for t in tools if t["name"] == name)
    method, path = tool["_route"]
    args = dict(arguments)
    query, body = {}, {}
    for k in list(args):
        if "{" + k + "}" in path:
            path = path.replace("{" + k + "}", str(args.pop(k)))
    if method == "GET":
        query = args
    else:
        body = {**args, **({"requested_by": identity} if name == "request_approval" else {})}
    headers = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
    for attempt in range(retries + 1):
        r = requests.request(method, api + path, params=query or None, json=body or None, headers=headers, timeout=90)
        if attempts is not None:
            attempts.append({"status": r.status_code, "retry_after": r.headers.get("Retry-After"),
                             "idempotency_key": idempotency_key})
        if r.status_code in (429, 503) and attempt < retries:
            time.sleep(float(r.headers.get("Retry-After", 1)))
            continue
        return r.status_code, r.json()


def describe(tools):
    return json.dumps(public(tools), indent=1)
