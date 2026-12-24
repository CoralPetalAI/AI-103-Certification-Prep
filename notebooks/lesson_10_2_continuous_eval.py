"""Lesson 10.2: put a continuous evaluation rule on your disruption agent, send it traffic, read the scores, turn it off.

This is the script behind scenes 10.2.4 of the lesson. No lab runs it: read it, and run it only if you want to pay for it.
On 21 Dec 2026, one response cost about 3 cents at list prices: the agent about 6,900 tokens plus one file search, the
judge about 19,600 tokens for the three evaluators.

A continuous evaluation rule scores an agent's responses as they complete (event `responseCompleted`), with the
evaluators of an evaluation you create for the `responses` scenario, judged by a model deployment you name. The
results are evaluation runs you can list; the scores show on the Evaluations page and on the agent's Monitor tab. Two
things must be in place first: an Application Insights resource connected to the project (Lesson 1.4's setup doesn't
make one), and the role Foundry User for the project's managed identity on the Foundry resource. `role` prints that
identity's principal id and the roles it holds.

Run it from the root of your fork, after Lessons 5.1 to 5.3 (the disruption agent and its policy library), with the
script of Lab 5.6 in notebooks/, the mock booking API running (`python -m nexa_air_api`), and FOUNDRY_PROJECT_ENDPOINT
set to your project's endpoint:

    python notebooks/lesson_10_2_continuous_eval.py role
    python notebooks/lesson_10_2_continuous_eval.py setup
    python notebooks/lesson_10_2_continuous_eval.py traffic --responses 20
    python notebooks/lesson_10_2_continuous_eval.py results
    python notebooks/lesson_10_2_continuous_eval.py off

Each step adds its output to continuous_eval_run.json (`--save` names another file). `on` turns the same rule back on.
Traffic = the test set's twenty policy questions (Lesson 5.6), one new conversation each, asked again from the top
until the agent has given --responses responses. The rule caps itself at --max-hourly evaluation runs an hour; runs
appear minutes after the responses, not at once.

A completed run is not always a scored one: `results` keeps each evaluator's status, error and threshold, and counts
them. `off` disables the rule (enabled = false); the evaluation and its runs stay, so you can read them later.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (ContinuousEvaluationRuleAction, EvaluationRule, EvaluationRuleEventType,
                                      EvaluationRuleFilter)
from azure.identity import DefaultAzureCredential
from openai import RateLimitError

HERE = Path(__file__).resolve().parent
AGENT = "nexa-disruption-agent"
JUDGE = "gpt-5.4-mini"
RULE_ID = "l10-2-disruption-continuous"
EVALUATORS = ["groundedness", "relevance", "coherence"]   # the pilot's three
PACE_SECONDS = 25                                          # agent (~7,000 tokens) + judge share 50,000 tokens a minute
warnings.filterwarnings("ignore", message="The Evals API is deprecated", category=DeprecationWarning)


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def project():
    return AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())


def az(*args):
    exe = shutil.which("az")            # on Windows it's az.cmd, which subprocess doesn't find by the bare name
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    return json.loads(subprocess.run([exe, *args, "-o", "json"], check=True, capture_output=True, text=True).stdout or "null")


# ---------------------------------------------------------------- role: who the service runs as
def role(p, saved):
    parts = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/")
    account, proj = parts[2].split(".")[0], parts[-1]
    acct = az("resource", "list", "--name", account, "--resource-type", "Microsoft.CognitiveServices/accounts")[0]
    pid = az("resource", "show", "--ids", f"{acct['id']}/projects/{proj}", "--query", "identity.principalId")
    roles = az("role", "assignment", "list", "--assignee", pid, "--all",
               "--query", "[].{role:roleDefinitionName, scope:scope}")
    read = {"read_utc": now(), "project_identity": "system-assigned", "principal_id": pid,
            "foundry_resource": acct["id"].split("/")[-1],
            "roles": [{"role": r["role"], "scope": r["scope"].split("/providers/")[-1]} for r in roles]}
    saved.setdefault("role_reads", []).append(read)   # read it before and after you assign the role
    return read


# ---------------------------------------------------------------- setup: the evaluation and the rule
def setup(p, saved, max_hourly):
    client = p.get_openai_client()
    criteria = [{"type": "azure_ai_evaluator", "name": n, "evaluator_name": f"builtin.{n}",
                 "initialization_parameters": {"deployment_name": JUDGE}} for n in EVALUATORS]
    ev = client.evals.create(name="l10-2-disruption-agent-continuous", testing_criteria=criteria,
                             data_source_config={"type": "azure_ai_source", "scenario": "responses"})
    rule = p.evaluation_rules.create_or_update(id=RULE_ID, evaluation_rule=EvaluationRule(
        display_name="Disruption agent, continuous (Lesson 10.2)",
        description="Groundedness, relevance and coherence on every completed response of the disruption agent",
        action=ContinuousEvaluationRuleAction(eval_id=ev.id, max_hourly_runs=max_hourly),
        event_type=EvaluationRuleEventType.RESPONSE_COMPLETED, filter=EvaluationRuleFilter(agent_name=AGENT),
        enabled=True))
    saved["setup"] = {"created_utc": now(), "eval_id": ev.id, "evaluators": EVALUATORS, "judge": JUDGE,
                      "rule": {k: v for k, v in rule.as_dict().items() if k != "systemData"}}
    return saved["setup"]


# ---------------------------------------------------------------- traffic: real responses from the agent
class AgentRef:
    """The project's OpenAI client, with every responses.create naming the agent: the evaluator can then find the
    response (through the agent's own endpoint it could not)."""
    def __init__(self, client, name):
        self._client, self._name = client, name

    def __getattr__(self, attr):
        return getattr(self._client, attr)

    @property
    def responses(self):
        client, name = self._client, self._name

        class Responses:
            def create(self, **kw):
                kw.setdefault("extra_body", {})["agent_reference"] = {"name": name, "type": "agent_reference"}
                return client.responses.create(**kw)
        return Responses()


def _lesson56():
    p = HERE.parent / "Lesson 5.6" / "evaluate_agent.py"
    if not p.exists():  # in the public repo both scripts sit side by side in notebooks/
        p = HERE / "lesson_5_6_evaluate_agent.py"
    spec = importlib.util.spec_from_file_location("evaluate_agent", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def traffic(p, saved, responses, api):
    l56 = _lesson56()
    questions = l56.policy_cases()
    latest = next(iter(p.agents.list_versions(agent_name=AGENT)))
    api_tools, _ = l56.agent51.tools(api)
    identity = f"{latest.name}:{latest.version}"
    out, sent = saved.setdefault("traffic", {"agent": identity, "route": "project endpoint + agent_reference",
                                             "started_utc": now(), "turns": []}), 0
    done = sum(t["rounds"] for t in out["turns"])
    with p.get_openai_client() as client:
        openai = AgentRef(client.with_options(max_retries=10), latest.name)
        while done < responses:
            case = questions[sent % len(questions)]
            sent += 1
            for attempt in range(6):
                try:
                    time.sleep(PACE_SECONDS)
                    conv = openai.conversations.create(metadata={"channel": "test set", "lesson": "10.2",
                                                                 "case": case["case_id"]})
                    turn = l56.run_turn(openai, conv.id, case["question"], api_tools, identity, api)
                    break
                except RateLimitError:
                    time.sleep(60)
            else:
                raise RuntimeError("rate limited six times in a row")
            done += turn["rounds"]
            out["turns"].append({"case_id": case["case_id"], "response_id": turn["response_id"], "rounds": turn["rounds"],
                                 "functions": [c["function"] for c in turn["calls"]],
                                 "file_searches": len(turn["file_searches"]), "input_tokens": turn["input_tokens"],
                                 "output_tokens": turn["output_tokens"], "sent_utc": now()})
            print(f"{done:>3} {case['case_id']}: {turn['rounds']} response(s)", file=sys.stderr)
    out["finished_utc"] = now()
    return {"questions": len(out["turns"]), "responses": done}


# ---------------------------------------------------------------- results: the evaluation runs the rule created
def evaluator_result(x):
    """One evaluator's result on one response: its score, or the error that took its place. A run can be
    "completed" while an evaluator inside it errored (status "error", score None), so keep both."""
    err = ((x.get("sample") or {}).get("error") or {}).get("message") or None
    kind = None
    if err:
        kind = ("429 token rate limit" if "429" in err and "token rate limit" in err else
                "429 rate limit" if "429" in err else err.split(":")[0][:80])
    return {"status": x.get("status"), "score": x.get("score"), "label": x.get("label"), "passed": x.get("passed"),
            "threshold": x.get("threshold"), "reason": x.get("reason"), "error": err[:300] if err else None,
            "error_kind": kind}


def judge_limits():
    """The judge deployment's own limits (read only): every evaluator call spends from them."""
    parts = os.environ["FOUNDRY_PROJECT_ENDPOINT"].split("/")
    acct = az("resource", "list", "--name", parts[2].split(".")[0], "--resource-type", "Microsoft.CognitiveServices/accounts")[0]
    d = az("cognitiveservices", "account", "deployment", "show", "-g", acct["id"].split("/")[4], "-n", acct["name"],
           "--deployment-name", JUDGE)
    lim = {x["key"]: x["count"] for x in d["properties"].get("rateLimits", [])}
    return {"deployment": JUDGE, "sku": d["sku"]["name"], "capacity": d["sku"]["capacity"],
            "tokens_per_minute": lim.get("token"), "requests_per_minute": lim.get("request")}


def results(p, saved, wait_minutes=30):
    """Every run the rule made (one per response, named after it), its status, and each evaluator's result on this
    traffic's responses: a score, or the error in its place. A failed run keeps its error too."""
    client = p.get_openai_client()
    eid = saved["setup"]["eval_id"]
    ours = {t["response_id"] for t in saved["traffic"]["turns"]}
    deadline = time.time() + 60 * wait_minutes
    while True:
        runs = list(client.evals.runs.list(eval_id=eid, limit=100))
        seen = {r.name.split(" - ")[-1].split(" ")[0] for r in runs}
        pending = [r for r in runs if r.status not in ("completed", "failed", "canceled")]
        if (ours <= seen and not pending) or time.time() > deadline:
            break
        time.sleep(60)
    scored, statuses, all_runs, usage = [], {}, [], {"prompt_tokens": 0, "completion_tokens": 0}
    for r in runs:
        rid = r.name.split(" - ")[-1].split(" ")[0]
        d = r.to_dict()
        if r.status == "failed" and not d.get("error"):        # the list leaves a run's error out: read the run itself
            d = client.evals.runs.retrieve(run_id=r.id, eval_id=eid).to_dict()
        all_runs.append({"run_id": r.id, "response_id": rid, "this_traffic": rid in ours, "status": r.status,
                         "created_utc": datetime.fromtimestamp(r.created_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "error": (d.get("error") or {}).get("message", "")[:300] or None,
                         "judge_tokens": sum(u["prompt_tokens"] + u["completion_tokens"] for u in (d.get("per_model_usage") or [])[:1])})
        if rid not in ours:
            continue
        statuses[r.status] = statuses.get(r.status, 0) + 1
        for u in (d.get("per_model_usage") or [])[:1]:     # the judge model (the second row repeats it)
            usage["prompt_tokens"] += u["prompt_tokens"]
            usage["completion_tokens"] += u["completion_tokens"]
        for o in client.evals.runs.output_items.list(run_id=r.id, eval_id=eid):
            o = o.to_dict()
            scored.append({"run_id": r.id, "created_utc": datetime.fromtimestamp(r.created_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                           "results": {x["name"]: evaluator_result(x) for x in o.get("results", [])}})
    summary, kinds = {}, {}
    for n in EVALUATORS:
        rows = [x["results"][n] for x in scored if n in x["results"]]
        s = [x["score"] for x in rows if x.get("score") is not None]
        errs = [x for x in rows if x.get("error")]
        for x in errs:
            kinds[x["error_kind"]] = kinds.get(x["error_kind"], 0) + 1
        summary[n] = {"results": len(rows), "scored": len(s), "errors": len(errs),
                      "mean": round(sum(s) / len(s), 2) if s else None, "min": min(s) if s else None,
                      "passed": sum(bool(x.get("passed")) for x in rows),
                      "threshold": next((x["threshold"] for x in rows if x.get("threshold") is not None), None)}
    totals = {"evaluator_results": sum(v["results"] for v in summary.values()),
              "scored": sum(v["scored"] for v in summary.values()),
              "errors": sum(v["errors"] for v in summary.values()), "error_kinds": kinds}
    saved["results"] = {"read_utc": now(), "runs_on_eval": len(runs), "run_status": statuses,
                        "responses_sent": len(ours), "judge_usage": usage, "judge_limits": judge_limits(),
                        "totals": totals, "summary": summary,
                        "items": scored, "all_runs": all_runs}
    return {k: v for k, v in saved["results"].items() if k not in ("items", "all_runs")}


# ---------------------------------------------------------------- off and on: the same rule, disabled or enabled
def switch(p, saved, enabled):
    rule = p.evaluation_rules.get(RULE_ID).as_dict()
    rule["enabled"] = enabled
    rule = p.evaluation_rules.create_or_update(id=RULE_ID, evaluation_rule={k: v for k, v in rule.items()
                                                                           if k in ("displayName", "description", "action", "filter", "eventType", "enabled")})
    saved.setdefault("switches", []).append({"utc": now(), "enabled": rule.as_dict().get("enabled")})
    saved["on" if enabled else "off"] = saved["switches"][-1]
    return saved["switches"][-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["role", "setup", "on", "traffic", "results", "off"])
    ap.add_argument("--save", default="continuous_eval_run.json")
    ap.add_argument("--responses", type=int, default=20)
    ap.add_argument("--max-hourly", type=int, default=100)
    ap.add_argument("--api", default="http://127.0.0.1:8050")
    a = ap.parse_args()
    path = Path(a.save)
    saved = json.loads(path.read_text()) if path.exists() else {}
    p = project()
    out = {"role": lambda: role(p, saved), "setup": lambda: setup(p, saved, a.max_hourly),
           "traffic": lambda: traffic(p, saved, a.responses, a.api), "results": lambda: results(p, saved),
           "on": lambda: switch(p, saved, True), "off": lambda: switch(p, saved, False)}[a.step]()
    path.write_text(json.dumps(saved, indent=1, default=str) + "\n")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
