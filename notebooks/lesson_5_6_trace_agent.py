"""Lesson 5.6: trace one conversation with the disruption agent into the Application Insights resource connected to
your Foundry project, then read its spans back.

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed, your project's
endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1), Application Insights connected to the
project (Lab 4.6, section 3), and the mock booking API running in another terminal (`python -m nexa_air_api`):

    python notebooks/lesson_5_6_trace_agent.py run --save trace_run.json
    python notebooks/lesson_5_6_trace_agent.py read --save trace_run.json --resource <resource ID>

run turns tracing on with Agent Framework's FoundryChatClient.configure_azure_monitor(): the project hands over the
connection string, and the travelers' words stay out of the traces unless you pass enable_sensitive_data=True. It
sends one traveler's message to an agent with two read-only booking tools, and keeps the trace ID. Application
Insights needs a few minutes to show the trace. read then asks it for every span with that ID (a query in KQL), and
keeps each span's name, parent, duration, status and token counts. --resource is the full Azure resource ID of your
Application Insights; the environment variable APPLICATIONINSIGHTS_RESOURCE_ID works too. If you didn't create the
resource yourself, you need the Log Analytics Reader role on it. Keyless (Lesson 4.1). Cost: far less than one cent on
gpt-5.4-mini. It loads agent_tools.py. Lab 5.6 in Resources/ walks you through it.
"""
import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

import certifi

os.environ.setdefault("SSL_CERT_FILE", certifi.where())   # before any Azure import: aiohttp checks TLS with it
from agent_framework import Agent, tool  # noqa: E402
from agent_framework.foundry import FoundryChatClient  # noqa: E402
from azure.identity import DefaultAzureCredential  # noqa: E402
from opentelemetry import trace  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Lesson 5.1"))
import agent_tools  # noqa: E402

QUESTION = ("My flight Nexa Air 17 on Dec 22 was canceled and the new one you gave me leaves two days later. That "
            "doesn't work. I need to get to Munich sooner. Booking A27XBX. My last name is Wolf.")  # MSG023050, in English
INSTRUCTIONS = ("You help Nexa Air travelers whose flight was canceled, in chat. Look up the booking's options and "
                "offer at most two. The time now is 22 December 2026, 14:00 UTC; times from the tools are in UTC: "
                "say so. Keep replies short. Never say a change is made: an advisor approves it. The traveler writes "
                "in English: reply only in English.")


async def enable_tracing(client):
    """Send this process's spans to the project's Application Insights; message content stays out. Every trace is
    kept (sampling_ratio=1.0): the distro's default sampler keeps at most five traces a second and can drop a trace
    that starts right after setup."""
    await client.configure_azure_monitor(enable_sensitive_data=False, sampling_ratio=1.0)
    return trace.get_tracer("nexa_air.lesson_5_6")


def read_only_tools(api):
    schemas = agent_tools.tool_schemas(["get_booking", "get_booking_options"], api)

    @tool(description="A booking's flights, cabin and status; needs the traveler's last name")
    def get_booking(booking_reference: Annotated[str, "The six-character booking reference"],
                    last_name: Annotated[str, "The traveler's last name, as on the booking"]) -> str:
        return json.dumps(agent_tools.call(schemas, "get_booking", {"booking_reference": booking_reference,
                                                                    "last_name": last_name}, "disruption_agent", api)[1])

    @tool(description="Up to five alternatives with open seats for the booking's canceled flight")
    def get_booking_options(booking_reference: Annotated[str, "The six-character booking reference"],
                            last_name: Annotated[str, "The traveler's last name, as on the booking"]) -> str:
        return json.dumps(agent_tools.call(schemas, "get_booking_options", {"booking_reference": booking_reference,
                                                                            "last_name": last_name},
                                           "disruption_agent", api)[1])

    return [get_booking, get_booking_options]


async def run(client, api):
    tracer = await enable_tracing(client)
    agent = Agent(client=client, name="disruption_agent", instructions=INSTRUCTIONS, tools=read_only_tools(api))
    started = datetime.now(timezone.utc)
    with tracer.start_as_current_span("traveler_chat A27XBX") as span:
        trace_id = format(span.get_span_context().trace_id, "032x")
        result = await agent.run(QUESTION)
    trace.get_tracer_provider().force_flush()
    return {"trace_id": trace_id, "started_utc": started.isoformat(timespec="seconds"), "question": QUESTION,
            "reply": result.text}


SPANS = """union dependencies, requests
| where operation_Id == '{trace_id}'
| project timestamp, id, parent = operation_ParentId, name, duration_ms = duration, success,
          type, target, operation = tostring(customDimensions['gen_ai.operation.name']),
          tool = tostring(customDimensions['gen_ai.tool.name']),
          input_tokens = toint(customDimensions['gen_ai.usage.input_tokens']),
          output_tokens = toint(customDimensions['gen_ai.usage.output_tokens'])
| order by timestamp asc"""


def read(saved, resource):
    from azure.monitor.query import LogsQueryClient
    logs = LogsQueryClient(DefaultAzureCredential())
    started = datetime.fromisoformat(saved["started_utc"])
    res = logs.query_resource(resource, SPANS.format(trace_id=saved["trace_id"]),
                              timespan=(started - timedelta(minutes=5), started + timedelta(hours=2)))
    table = res.tables[0]
    cols = [c if isinstance(c, str) else c.name for c in table.columns]
    return [{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in zip(cols, row)} for row in table.rows]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["run", "read"])
    ap.add_argument("--api", default=agent_tools.API)
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--resource", default=os.environ.get("APPLICATIONINSIGHTS_RESOURCE_ID"))
    ap.add_argument("--save", required=True)
    a = ap.parse_args()
    path = Path(a.save)
    if a.command == "run":
        client = FoundryChatClient(project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], model=a.deployment,
                                   credential=DefaultAzureCredential())
        client.client = client.client.with_options(max_retries=10)
        saved = asyncio.run(run(client, a.api))
        saved["model"] = a.deployment
        print(json.dumps(saved, indent=1, ensure_ascii=False))
    else:
        saved = json.loads(path.read_text(encoding="utf-8"))
        saved["spans"] = read(saved, a.resource)
        for s in saved["spans"]:
            print(f"{s['duration_ms']:>9.1f} ms  {s['name']}  {s['input_tokens'] or ''} {s['output_tokens'] or ''}")
    path.write_text(json.dumps(saved, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
