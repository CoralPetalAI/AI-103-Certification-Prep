"""Lesson 11.3: a trace that can stand as an audit record.

Run it from the root of your fork. It loads lesson_6_3_trace_app.py, which has to be in the same folder. Lab 11.3 in Resources/
goes through it step by step:

    python notebooks/lesson_11_3_audit_trace.py local --save audit_local.json      # no Azure, no cost
    python notebooks/lesson_11_3_audit_trace.py run --save audit_run.json
    python notebooks/lesson_11_3_audit_trace.py readback --save audit_run.json     # again later, free
    python notebooks/lesson_11_3_audit_trace.py run --approver advisor --save audit_advisor.json   # a refund an advisor may approve

run and readback need your project's Application Insights, and its ID in APPINSIGHTS_RESOURCE_ID, as in Lab 6.3.

action_span(): the span an agent action needs for audit, on top of Lesson 6.3's model-call spans: who acted (the
agent's identity), which tool, the arguments that identify the action but carry no traveler text, the approval id with
its decision and the approver's role, the idempotency key, and the API's answer (twice: http.response.status_code,
which the Azure Monitor exporter leaves out of customDimensions, and nexa.api.status, which it keeps). Message content stays
off (the OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT setting is left unset in production); this function chooses each
attribute itself, so nothing else reaches the trace.

run: one refund, end to end, on the mock API in this process, writing its audit log: the agent asks for the refund quote,
gpt-5.4-mini writes the one-line proposal a person reads (Lesson 6.3's traced call), the agent asks for approval, a person (a
supervisor: the refund is over the advisor's $1,000) decides, and the agent refunds with the approval id. Every agent action
gets an action span; the mock API's audit line carries `caller` (the X-Caller header) and `approval_id`, so the API's record and
the trace join on the approval id. The booking is the first, in reference order, with a canceled flight whose refund a supervisor
approves (--approver advisor: the first an advisor may approve). Then the spans are read back from Application Insights with KQL
(they take two to five minutes to arrive). Cost: one gpt-5.4-mini call, under a cent.

local: the same refund with no Azure: the proposal is a fixed sentence instead of the model's, and the spans stay in this
process (`spans_sent` in the saved file; there is no `readback`). --save writes the file next to this script, in notebooks/.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import time
import uuid
from datetime import timedelta
from pathlib import Path

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode

HERE = Path(__file__).resolve().parent
SERVICE = "nexa-air-audit"
tracer = trace.get_tracer("nexa-air")
AGENT_ID = "disruption_agent"       # the identity the Lesson 5.5 flow asks for approval under; in production, the
                                    # agent's Microsoft Entra agent ID
APPROVERS = {"supervisor": "Customer Service supervisor, Kansas City", "advisor": "Customer Service advisor, Kansas City"}


def pseudonym(value):
    """A booking reference identifies a traveler: the trace keeps a stable pseudonym, not the value. It is still personal
    data: a plain hash of six characters can be reversed by trying them all. In production, use a keyed hash
    (hmac.new(key, value.encode(), hashlib.sha256)) with the key in Key Vault."""
    return hashlib.sha256(value.encode()).hexdigest()[:12]


# ---- action_span: one agent action, recorded for audit
def action_span(tool, booking_reference, approval, idempotency_key, call):
    with tracer.start_as_current_span(f"execute_tool {tool}", kind=SpanKind.CLIENT) as span:
        span.set_attributes({
            "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": tool,
            "gen_ai.agent.id": AGENT_ID,                          # who acted
            "nexa.booking": pseudonym(booking_reference),         # for whom, as a pseudonym (still personal data:
                                                                  # limit who can read it)
            "nexa.approval_id": approval.get("approval_id", ""),  # under which approval
            "nexa.approval.decision": approval.get("status", "none"),
            "nexa.approval.approver_role": approval.get("approver_role", ""),
            "nexa.idempotency_key": idempotency_key or "",
        })
        response = call()
        span.set_attributes({"http.response.status_code": response.status_code,  # with what result: the OpenTelemetry
                             "nexa.api.status": response.status_code})           # name, which the Azure Monitor exporter
        # leaves out of customDimensions (and this span isn't an HTTP call, so resultCode reads "0"): keep our own too
        made = response.json().get("approval_id") if response.status_code == 201 and not approval else None
        if made:                                                  # a new approval: its id comes back in the answer
            span.set_attribute("nexa.approval_id", made)
        if response.status_code >= 400:
            span.set_status(Status(StatusCode.ERROR))
        return response


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sibling(lesson, name):
    """An earlier lesson's script: beside this one in your fork's notebooks/ (lesson_6_3_trace_app.py), or in its own
    lesson folder."""
    for p in (HERE / f"lesson_{lesson.replace('.', '_')}_{name}.py", HERE.parent / f"Lesson {lesson}" / f"{name}.py"):
        if p.exists():
            return p
    sys.exit(f"Lesson {lesson}'s {name} script isn't beside this one: get it from the public repo's notebooks/ first")


def setup():
    """Lesson 6.3's setup, with one change: the mock API runs in this process, so its own FastAPI server spans are
    left out (they would start traces of their own). The in-memory copy keeps exactly what was sent, for the file."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential
    from azure.monitor.opentelemetry import configure_azure_monitor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    configure_azure_monitor(connection_string=project.telemetry.get_application_insights_connection_string(),
                            resource=Resource.create({"service.name": SERVICE}), sampling_ratio=1.0,
                            instrumentation_options={"fastapi": {"enabled": False}})
    sent = InMemorySpanExporter()
    trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(sent))
    return project.get_openai_client().with_options(max_retries=8), sent


def setup_local():
    """No Azure: the spans stay in this process, in the same in-memory copy."""
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    kept, provider = InMemorySpanExporter(), TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(kept))
    trace.set_tracer_provider(provider)
    return None, kept


def first_refund(api, lookups, role):
    rows = lookups._rows("""SELECT DISTINCT b.pnr, t.last_name FROM m_bookings b JOIN m_travelers t USING (traveler_id)
                            JOIN m_booking_segments s USING (pnr) JOIN m_flights f USING (flight_id)
                            WHERE f.status = 'canceled' ORDER BY b.pnr""", [])
    for r in rows:
        q = api.get(f"/bookings/{r['pnr']}/refund", params={"last_name": r["last_name"]})
        if q.status_code == 200 and q.json()["approver_role"] == role:
            return r["pnr"], r["last_name"]


def propose(oc, deployment, quote, role):
    """The one sentence a person reads before deciding: the model's (Lesson 6.3's traced call), or a fixed one (local)."""
    if oc is None:
        return f"Refund ${quote['refund_usd']:,.2f}: {quote['canceled']} was canceled.", None
    r = load("trace_app", sibling("6.3", "trace_app")).TracedClient(oc).responses.create(
        model=deployment, reasoning={"effort": "none"}, max_output_tokens=120,
        instructions=f"Write the one sentence a Customer Service {role} reads before approving this refund: "
                     "the amount in US dollars, the canceled flight and the basis. No names.",
        input=json.dumps({k: quote[k] for k in ("refund_usd", "canceled", "refunded_flights", "basis")}))
    return r.output_text.strip(), r


def run(oc, deployment, run_id, audit_file, role):
    sys.path.insert(0, str(next(p for p in (HERE.parent, HERE.parent / "Lesson 5.1")     # your fork's root, or the
                                if (p / "nexa_air_api").is_dir())))                      # Lesson 5.1 folder
    from fastapi.testclient import TestClient
    from nexa_air_api import app as api_app
    api = TestClient(api_app.create_app(audit=str(audit_file)))
    ref, last = first_refund(TestClient(api_app.create_app(audit=None)), api_app.lookups, role)
    agent = {"X-Caller": AGENT_ID}
    with tracer.start_as_current_span("refund_request") as root:
        root.set_attributes({"nexa.run": run_id, "gen_ai.agent.id": AGENT_ID, "nexa.booking": pseudonym(ref)})
        quote = action_span("get_refund_quote", ref, {}, None,
                            lambda: api.get(f"/bookings/{ref}/refund", params={"last_name": last}, headers=agent)).json()
        proposal, r = propose(oc, deployment, quote, role)
        asked = action_span("request_approval", ref, {}, None, lambda: api.post("/approvals", headers=agent, json={
            "action": "refund", "booking_reference": ref, "summary": proposal, "amount_usd": quote["refund_usd"],
            "requested_by": AGENT_ID})).json()
        # a person decides, in the approvals app: not an agent action, so no agent span; the API's audit line has it
        person = APPROVERS[role]
        decided = api.post(f"/approvals/{asked['approval_id']}", headers={"X-Caller": person}, json={
            "decision": "approved", "approver": person, "approver_role": role}).json()
        key = f"refund-{decided['approval_id']}"
        refund = action_span("create_refund", ref, decided, key, lambda: api.post(
            "/refunds", headers={**agent, "Idempotency-Key": key}, json={
                "booking_reference": ref, "amount_usd": quote["refund_usd"], "approval_id": decided["approval_id"],
                "reason": "canceled flight, traveler declined a new flight"}))
        trace_id = format(root.get_span_context().trace_id, "032x")
    return {"trace_id": trace_id, "booking": pseudonym(ref), "refund_usd": quote["refund_usd"],
            "approver_role_needed": quote["approver_role"], "model": r and r.model, "proposal": proposal,
            "usage": r and {"input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens},
            "approval": {k: decided[k] for k in ("approval_id", "status", "approver_role", "requested_by")},
            "refund": {"status": refund.status_code, "refund_id": refund.json().get("refund_id")}}


def spans_sent(exporter):
    """What went to Application Insights: our spans' names and attributes (the azure SDK's own spans left out)."""
    keep = []
    for s in exporter.get_finished_spans():
        if s.instrumentation_scope.name != "nexa-air":
            continue
        keep.append({"name": s.name, "span_id": format(s.context.span_id, "016x"),
                     "parent_id": format(s.parent.span_id, "016x") if s.parent else None,
                     "kind": s.kind.name, "attributes": dict(s.attributes)})
    return keep


def readback(trace_id, minutes=15, want=5):
    """The trace's spans as Application Insights stored them (customDimensions = the attributes)."""
    from azure.identity import DefaultAzureCredential
    from azure.monitor.query import LogsQueryClient
    client = LogsQueryClient(DefaultAzureCredential())
    kql = (f'dependencies | where operation_Id == "{trace_id}" | order by timestamp asc '
           '| project timestamp, name, type, resultCode, success, customDimensions')
    # resultCode reads "0" for our own spans: the API's answer is in customDimensions["nexa.api.status"]
    deadline = time.time() + minutes * 60
    while True:
        table = client.query_resource(os.environ["APPINSIGHTS_RESOURCE_ID"], kql, timespan=timedelta(days=90)).tables[0]
        rows = [dict(zip(table.columns, [v.isoformat() if hasattr(v, "isoformat") else v for v in row]))
                for row in table.rows]
        if len(rows) >= want or time.time() > deadline:
            for r in rows:
                if isinstance(r["customDimensions"], str):
                    r["customDimensions"] = json.loads(r["customDimensions"])
            return rows
        time.sleep(30)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["run", "readback", "local"])
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--approver", choices=list(APPROVERS), default="supervisor", help="who may approve the refund we trace")
    ap.add_argument("--save")
    a = ap.parse_args()
    if a.step == "readback" and not a.save:
        ap.error("readback needs --save, the file your run saved")
    if a.step == "readback":                 # read the saved run's trace again (free): only "readback" changes
        result = json.loads((HERE / a.save).read_text(encoding="utf-8"))
        if result["model"] is None:
            sys.exit(f"{a.save} is a local run: nothing was sent to Application Insights")
        rows = readback(result["trace_id"], want=len(result["spans_sent"]))
        if not rows:
            sys.exit(f"no spans in Application Insights for this trace yet: try again later ({a.save} is unchanged)")
        result["readback"] = rows
        (HERE / a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return print(json.dumps([(r["name"], r["customDimensions"].get("nexa.api.status")) for r in result["readback"]]))
    oc, exporter = setup() if a.step == "run" else setup_local()
    run_id = uuid.uuid4().hex[:8]
    with tempfile.TemporaryDirectory() as tmp:
        audit_file = Path(tmp) / "nexa_air_api_audit.jsonl"
        result = {"run": run_id, "service": SERVICE, **run(oc, a.deployment, run_id, audit_file, a.approver)}
        trace.get_tracer_provider().force_flush()
        result["api_audit"] = [json.loads(x) for x in audit_file.read_text(encoding="utf-8").splitlines()]
    result["spans_sent"] = spans_sent(exporter)
    for line in result["api_audit"]:          # the traveler's last name travels in the quote's query: not in the file
        line["query"] = "last_name=<redacted>" if line["query"].startswith("last_name=") else line["query"]
    if a.step == "run":
        result["readback"] = readback(result["trace_id"], want=len(result["spans_sent"]))
    if a.save:
        (HERE / a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("run", "trace_id", "proposal", "approval", "refund")}, indent=1))


if __name__ == "__main__":
    main()
