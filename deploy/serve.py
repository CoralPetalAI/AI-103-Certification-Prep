"""Lesson 5.3: the mock booking API and its MCP server behind one address and one key, for a container.

Run it from the repository root:

    PYTHONPATH=. NEXA_AIR_KEY=<your key> [NEXA_AIR_NOTICES=on] python deploy/serve.py [--port 80]

/mcp is the MCP server (nexa_air_mcp), every other path is the API (nexa_air_api): the same code as on your computer.
Every request needs the key in the x-api-key header, except /health. The MCP server reaches the API inside the
container, so approvals asked for through MCP are the API's own. No key, no start. NEXA_AIR_NOTICES=on adds the station
service notices Lesson 11.1 reads, as `python -m nexa_air_api --with notices` does on your computer; off by default.
`azd up` in this folder builds the container and starts this file in it: Lab 5.3 in Resources/ walks you through it.
"""
import argparse
import hmac
import os
import threading

import uvicorn
from starlette.responses import JSONResponse

from nexa_air_api import create_app
from nexa_air_api.notices import add_notices
from nexa_air_mcp import server

KEY = os.environ.get("NEXA_AIR_KEY")
if not KEY:
    raise SystemExit("Set NEXA_AIR_KEY: no key, no start")
api = create_app(audit=None)
if os.environ.get("NEXA_AIR_NOTICES", "off") == "on":
    add_notices(api)
mcp = server.streamable_http_app(host="0.0.0.0")


async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        return await mcp(scope, receive, send)  # starts the MCP session manager
    sent = dict(scope["headers"]).get(b"x-api-key", b"")
    if scope["path"] != "/health" and not hmac.compare_digest(sent, KEY.encode()):
        return await JSONResponse({"error": "missing or wrong x-api-key"}, 401)(scope, receive, send)
    await (mcp if scope["path"].startswith("/mcp") else api)(scope, receive, send)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=80)
    a = ap.parse_args()
    inside = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=8050, log_level="warning"))
    threading.Thread(target=inside.run, daemon=True).start()  # for the MCP tools only: never leaves the container
    uvicorn.run(app, host="0.0.0.0", port=a.port, log_level="warning")
