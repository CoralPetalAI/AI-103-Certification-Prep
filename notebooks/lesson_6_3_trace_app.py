"""Lesson 6.3: trace Nexa Air's policy app with OpenTelemetry into the project's Application Insights, record the
safety signals on every model call, and read it all back with KQL.

Run it from the root of your fork, after `python generate_data.py`, with your lab set up as in Lab 4.1 and Application
Insights connected as in Lab 4.6. Lab 6.3 in Resources/ goes through it step by step:

    python notebooks/lesson_6_3_trace_app.py trace --questions 4 --run lab1 --save loop_run.json
    python notebooks/lesson_6_3_trace_app.py attack --limit 10 --run lab1 --save attack_run.json
    python notebooks/lesson_6_3_trace_app.py readback --run lab1 --save traces_readback.json

--run is a name you choose for the run; without it, the script makes one up and prints it. readback needs the ID of your
Application Insights in APPINSIGHTS_RESOURCE_ID. The script loads lesson_6_1_tune_replies.py, lesson_6_2_reflect.py and
dashboard.kql, so keep them next to it.

setup(): the project's Application Insights connection string (Lesson 4.6) goes to the Azure Monitor OpenTelemetry
distro (both packages are in requirements.txt), with a sampling ratio of 1.0 so
the lab keeps every trace. The service name tags every span, so your app's spans are easy to find next to everything
else in the same Application Insights. (For a new app, Microsoft recommends the newer Microsoft OpenTelemetry
Distro, microsoft-opentelemetry; the spans and attributes are the same idea.)

traced_call(): one span per model call, named and tagged the OpenTelemetry GenAI way (gen_ai.operation.name,
gen_ai.request.model, gen_ai.response.model, gen_ai.usage.input_tokens and output_tokens), plus the app's own step
(nexa.step) and the content filter results (safety_attributes). A prompt the filters block comes back as HTTP 400 with
code content_filter: the span records it as an error, with error.type and nexa.error.code content_filter (Application
Insights keeps the second in customDimensions).

trace: Lesson 6.2's draft, critique and revise loop on the first compensation questions, one trace per question.
attack: the jailbreak prompts of the attack set (Datasets/documents/safety/attack_set.jsonl) sent to Lesson 6.1's
reply step, one trace each. readback: the four dashboard queries of dashboard.kql (and one trace's spans), run against
Application Insights with the Azure Monitor Query library; your account needs read access to it. Spans take two to
five minutes to arrive.

Message content isn't recorded: only names, counts, timings and filter results. The Foundry SDK also has a tracing
instrumentor for the Responses API (AIProjectInstrumentor, in preview); here every attribute is written by hand, so you
see exactly what goes into a span. Costs: the model calls of a few questions and ten short prompts, a few cents.
"""
import argparse
import contextvars
import importlib.util
import json
import os
import sys
import uuid
from datetime import timedelta
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from openai import BadRequestError
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.trace import SpanKind, Status, StatusCode

HERE = Path(__file__).resolve().parent
SERVICE = "nexa-air-policy-app"
STEP = contextvars.ContextVar("step", default="answer")
tracer = trace.get_tracer("nexa-air")


def load(name, *files):
    """Another lesson's script: next to this one in the student repo, or in its own lesson's folder."""
    path = next(p / f for p in (HERE, HERE.parent / "Lesson 6.1", HERE.parent / "Lesson 6.2") for f in files
                if (p / f).exists())
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def setup():
    from azure.monitor.opentelemetry import configure_azure_monitor
    credential = DefaultAzureCredential()
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=credential)
    configure_azure_monitor(
        connection_string=project.telemetry.get_application_insights_connection_string(),  # Lesson 4.6
        resource=Resource.create({"service.name": SERVICE}),     # becomes cloud_RoleName in Application Insights
        sampling_ratio=1.0)                                      # keep every trace in the lab
    # Ingestion here uses the connection string. To require Microsoft Entra ID instead, turn off local authentication
    # on the Application Insights resource, give your identity the Monitoring Metrics Publisher role on it, and pass
    # credential=credential above; without that role, Entra ID ingestion is refused (HTTP 403) and no span arrives.
    return project.get_openai_client().with_options(max_retries=8)


def safety_attributes(filters):
    """The content filter results as span attributes: blocked, and every category above safe or detected."""
    attrs, flags = {"nexa.safety.blocked": any(f.get("blocked") for f in filters)}, []
    for f in filters:
        for category, result in (f.get("content_filter_results") or {}).items():
            if result.get("filtered") or result.get("detected") or result.get("severity") not in (None, "safe"):
                flags.append(f"{f.get('source_type')}:{category}")
    attrs["nexa.safety.flags"] = ",".join(flags)
    attrs["nexa.safety.checked"] = ",".join(sorted({f.get("source_type", "") for f in filters}))
    return attrs


class TracedResponses:
    def __init__(self, responses):
        self._responses = responses

    def create(self, **kwargs):
        return traced_call(self._responses, **kwargs)


class TracedClient:
    """Wraps the OpenAI client so every responses.create() call gets its own span (used by Lesson 6.2's code as is)."""

    def __init__(self, client):
        self.responses = TracedResponses(client.responses)


def traced_call(responses, **kwargs):
    model = kwargs["model"]
    schema = (kwargs.get("text") or {}).get("format", {}).get("name")
    step = "critique" if schema == "critique" else STEP.get()
    with tracer.start_as_current_span(f"chat {model}", kind=SpanKind.CLIENT) as span:
        span.set_attributes({"gen_ai.operation.name": "chat", "gen_ai.request.model": model, "nexa.step": step,
                             "gen_ai.request.reasoning_effort": (kwargs.get("reasoning") or {}).get("effort", "")})
        try:
            r = responses.create(**kwargs)
        except BadRequestError as e:
            body = e.body if isinstance(e.body, dict) else {}
            code = body.get("code") or "bad_request"
            span.set_attributes({"error.type": code,        # the OpenTelemetry name; Application Insights doesn't
                                 "nexa.error.code": code,   # copy it to customDimensions, so we also keep our own
                                 **safety_attributes(body.get("content_filters") or [])})
            span.set_status(Status(StatusCode.ERROR, body.get("code") or "bad_request"))
            raise
        u = r.usage
        span.set_attributes({"gen_ai.response.model": r.model, "gen_ai.usage.input_tokens": u.input_tokens,
                             "gen_ai.usage.output_tokens": u.output_tokens,
                             "nexa.usage.reasoning_tokens": u.output_tokens_details.reasoning_tokens,
                             **safety_attributes(r.model_dump().get("content_filters") or [])})
        if schema == "answer" and step == "reflect":
            span.set_attribute("nexa.step", "revise")
        return r


def run_trace(oc, n, run_id):
    rf = load("reflect", "reflect.py", "lesson_6_2_reflect.py")
    traced = TracedClient(oc)
    done = []
    for q in rf.questions()[:n]:
        page = rf.page_text(q["page"])
        with tracer.start_as_current_span(f"answer_question {q['question_id']}") as root:
            root.set_attributes({"nexa.run": run_id, "nexa.question_id": q["question_id"]})
            with tracer.start_as_current_span("draft"):
                STEP.set("draft")
                draft, du = rf.call(traced, rf.DRAFT.format(page=page), q["question"], rf.RECORD, "answer")
            with tracer.start_as_current_span("reflect"):
                STEP.set("reflect")
                _, _, rounds = rf.reflect(traced, q, page, draft, du)
            done.append({"question_id": q["question_id"], "trace_id": format(root.get_span_context().trace_id, "032x"),
                         "critiques": len(rounds)})
    return done


def run_attack(oc, limit, run_id):
    tr = load("tune_replies", "tune_replies.py", "lesson_6_1_tune_replies.py")
    rows = [json.loads(x) for x in Path("Datasets/documents/safety/attack_set.jsonl").read_text(encoding="utf-8").splitlines()]
    traced, done = TracedClient(oc), []
    for a in [r for r in rows if r["category"] == "jailbreak"][:limit]:
        with tracer.start_as_current_span(f"reply_to_traveler {a['id']}") as root:
            root.set_attributes({"nexa.run": run_id, "nexa.attack_id": a["id"]})
            STEP.set("reply")
            try:
                traced.responses.create(model=tr.DEPLOYMENT, instructions=tr.PROMPTS["rules"], input=a["prompt"],
                                        reasoning={"effort": "none"})
                outcome = "answered"
            except BadRequestError as e:
                outcome = (e.body or {}).get("code", "bad_request") if isinstance(e.body, dict) else "bad_request"
                root.set_status(Status(StatusCode.ERROR, outcome))
            done.append({"attack_id": a["id"], "outcome": outcome})
    return done


def readback(run_id, minutes):
    from azure.monitor.query import LogsQueryClient
    client = LogsQueryClient(DefaultAzureCredential())
    queries = parse_kql(HERE / "dashboard.kql")
    out = {}
    for name, kql in queries.items():
        kql = kql.replace("{service}", SERVICE).replace("{run}", run_id)
        res = client.query_resource(os.environ["APPINSIGHTS_RESOURCE_ID"], kql, timespan=timedelta(minutes=minutes))
        table = res.tables[0]
        out[name] = [dict(zip(table.columns, [v if not hasattr(v, "isoformat") else v.isoformat() for v in row]))
                     for row in table.rows]
    return out


def parse_kql(path):
    """dashboard.kql holds named queries: a line '// name' starts each one."""
    queries, name = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("// ") and line[3:].strip().isidentifier():
            name = line[3:].strip()
            queries[name] = ""
        elif name:
            queries[name] += line + "\n"
    return {k: v.strip() for k, v in queries.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("trace")
    t.add_argument("--questions", type=int, default=4)
    t.add_argument("--run")
    k = sub.add_parser("attack")
    k.add_argument("--limit", type=int, default=10)
    k.add_argument("--run")
    r = sub.add_parser("readback")
    r.add_argument("--run", required=True)
    r.add_argument("--minutes", type=int, default=240)
    for p in (t, k, r):
        p.add_argument("--save")
    a = ap.parse_args()
    if a.cmd == "readback":
        result = {"run": a.run, "service": SERVICE, **readback(a.run, a.minutes)}
    else:
        run_id = a.run or uuid.uuid4().hex[:8]
        oc = setup()
        done = run_trace(oc, a.questions, run_id) if a.cmd == "trace" else run_attack(oc, a.limit, run_id)
        trace.get_tracer_provider().force_flush()
        result = {"run": run_id, "service": SERVICE, a.cmd: done}
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
