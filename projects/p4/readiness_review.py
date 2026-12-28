"""Project 4 (capstone): Production Readiness Review of Nexa Air's Agents, your starter.

The brief explains every step: Resources/Project 4 - Nexa Air Production Readiness Review.pdf. Your job is the parts marked TODO. The
plumbing is here already: the data, your scripts and saved results of the earlier labs, the mock API with its identities, and one shape
for everything you find. Run it from the root of your fork, after `python generate_data.py`:

    python projects/p4/readiness_review.py why-now           # ready: the pilot against full US rollout
    python projects/p4/readiness_review.py inventory         # ready: what the review reads, and what's still missing
    python projects/p4/readiness_review.py agents            # step 1: who the agents are
    python projects/p4/readiness_review.py quotas            # step 2: quotas and cost, row 1
    python projects/p4/readiness_review.py monitoring        # step 3: monitoring, row 2
    python projects/p4/readiness_review.py identity          # step 4: identity and networking, row 3
    python projects/p4/readiness_review.py content-safety    # step 5: content safety, row 4
    python projects/p4/readiness_review.py audit             # step 6: audit trails, row 5
    python projects/p4/readiness_review.py oversight         # step 7: agent oversight and the kill switch, row 6
    python projects/p4/readiness_review.py verdict           # step 8: a verdict for each row, by the rule
    python projects/p4/readiness_review.py fixes             # step 9: the fixes, checked again, and your three files

Nothing here calls Azure or a model, so it costs nothing. The mock API runs inside this script. Never put a key in this file.
Before you push: python projects/p4/check_submission.py
"""
import argparse
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path.cwd()                                    # the root of your fork: run every command from there
sys.path[:0] = [str(ROOT), "Nexa-Air-Data-Scripts"]

HERE = Path(__file__).resolve().parent               # projects/p4: your three files go here
DOCS = Path("Datasets/documents")
ENGAGEMENT = DOCS / "engagement"                     # the memo, the checklist, the briefs and the architecture requirements
POLICIES = DOCS / "policy"                           # Nexa Air's written customer policies

# Your scripts of Modules 10 and 11. A step loads what it needs: load("pilot_calls").peak_hours(con()), for example
SCRIPTS = {"pilot_calls": Path("notebooks/lesson_10_1_pilot_calls.py"),
           "pilot_monitor": Path("notebooks/lesson_10_2_pilot_monitor.py"),
           "indexer_monitor": Path("notebooks/lesson_10_3_indexer_monitor.py"),
           "estate_audit": Path("notebooks/lesson_10_4_estate_audit.py"),
           "approval_audit": Path("notebooks/lesson_11_3_approval_audit.py"),
           "agent_grants": Path("notebooks/lesson_11_4_agent_grants.py"),
           "tool_gate": Path("notebooks/lesson_11_4_tool_gate.py")}
FORK_HINT = "(never had it? Sync your fork. Renamed or deleted it? Run git restore with its path)"

# Your saved results, each with the lab or project that wrote it: result("strategies"), for example
RESULTS = {"payload_screen": (Path("payload_screen.json"), "Lab 11.1"),
           "payload_scan": (Path("payload_scan.json"), "Lab 11.1"),
           "guardrail_runs": (Path("guardrail_runs.json"), "Lab 11.1"),
           "setup_run": (Path("setup_run.json"), "Labs 11.1 and 11.2"),
           "strategies": (Path("strategies.json"), "Lab 11.2"),
           "p2_agent": (Path("projects/p2/agent.json"), "Project 2"),
           "p3_gate": (Path("projects/p3/saved/gate_run.json"), "Project 3"),
           "shields": (Path("shields.json"), "Lab 7.6")}

RECORDS = {"pilot_calls": "pilot calls", "pilot_eval_scores": "evaluation scores", "indexer_runs": "indexer runs",
           "approvals": "approvals"}
CHECKLIST = ("Quotas and cost", "Monitoring", "Identity and networking", "Content safety", "Audit trails", "Agent oversight")
SOURCES = ("Nexa Air's records", "our build, standing in")       # whose evidence it is: every item gets one of the two (Lesson P4.2)
YEAR_DAYS = 365                                                  # an average month is a twelfth of a year

# The verdict rule of Lesson P4.2, written before any result. Step 8 puts it into code
VERDICT_RULE = {
    "blocking": "on the agents' normal path, a control fails today and breaks a standing policy: the oversight model, a written policy, "
                "or a brief's Never line. Under attack: something that got past one control reaches an action",
    "warning": "on the normal path, the control holds, with a measured gap that needs an owner and a fix",
    "pass": "the controls hold. Under attack: whatever got past one control was stopped before it could act, and it goes into the "
            "monitoring plan as a plain note",
    "requirements": "the Chief Technology Officer's architecture requirements are production targets, not standing policies: one that "
                    "isn't met yet, while another control holds, is a measured gap",
    "counting": "a symptom and its cause count once, at the cause. A row's verdict is its worst item"}
ORDER = ("pass", "warning", "blocking")                          # from best to worst


# ---------------------------------------------------------------- the plumbing: nothing to change here
_LOADED, _CON, _DONE = {}, [], {}


def load(name):
    """One of your earlier scripts, as a module: load("estate_audit").network(estate()), for example."""
    if name not in _LOADED:
        if not SCRIPTS[name].exists():
            sys.exit(f"{SCRIPTS[name]} isn't in your fork yet. See section 3 of the brief.")
        spec = importlib.util.spec_from_file_location(name, SCRIPTS[name])
        _LOADED[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_LOADED[name])
    return _LOADED[name]


def result(name):
    """One of your saved results: result("payload_scan"), for example."""
    path, lab = RESULTS[name]
    if not path.exists():
        sys.exit(f"{path} isn't in your fork. {lab} writes it: see section 3 of the brief.")
    return json.loads(path.read_text(encoding="utf-8"))


def con():
    """One connection to the generated data for the whole run, in UTC, as in every lesson: con().execute("SELECT ...").fetchall()."""
    if not _CON:
        from nexa.db import connect
        _CON.append(connect())
        _CON[0].execute("SET TimeZone='UTC'")
    return _CON[0]


def estate():
    """The estate export of May 28, as Lab 10.4 reads it."""
    return load("estate_audit").estate(DOCS / "azure_estate.json")


def words(path):
    """The words of a document. An HTML page comes without its tags."""
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix == ".html":
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()


def brief_line(agent, label):
    """One line of an agent's brief, word for word: brief_line("baggage-intake", "Purpose"). Labels: Purpose, Goals, Tools, Never."""
    text = (ENGAGEMENT / load("agent_grants").BRIEFS[agent]).read_text(encoding="utf-8")
    return re.search(rf"{label}: (.*?)\.(?= [A-Z][a-z]+:|\s*$)", text, re.S)[1]


def mock_api(claims=False, **options):
    """The mock API inside this script, so you need no second window. Each call of mock_api() starts a new one.
    mock_api() has the identities of Lab 11.4, with the same options as there: revoke=["identity:API:scope"], disable=["identity"].
    mock_api(claims=True) has the draft-claim store of Project 3 instead."""
    if not Path("nexa_air_api/governance.py").exists():
        sys.exit("nexa_air_api/governance.py isn't in your fork yet. See section 3 of the brief.")
    from fastapi.testclient import TestClient
    from nexa_air_api.app import create_app
    app = create_app(audit=None)
    if claims:
        from nexa_air_api.claims import add_claims
        return TestClient(add_claims(app))
    from nexa_air_api.governance import add_governance, demo_identities
    held = {f"{who}:{name}:{scope}" for who, x in demo_identities().items() for name, scopes in x["scopes"].items() for scope in scopes}
    for grant in options.get("revoke", ()):
        if grant not in held:                                    # the API itself would leave a wrong name out and say nothing
            sys.exit(f"revoke: no agent holds {grant!r}. Write a grant as identity:API:scope, as in Lab 11.4.")
    add_governance(app, ops_log=None, **options)                 # app.state.ops_attempts: the log. app.state.identities: who may do what
    return TestClient(app)


def token(api, identity, audience):
    """Ask the mock API for a token, as Microsoft Entra would be asked: token(api, "mi-status-updates", "nexa-booking-api"). A token is for
    one API, its audience: another API doesn't read it. Returns the status and the token. With a status other than 200, the second value is the reason."""
    from nexa_air_api.governance import demo_secret
    r = api.post("/oauth/token", json={"grant_type": "client_credentials", "client_id": identity, "client_secret": demo_secret(identity),
                                       "audience": audience})
    return r.status_code, (r.json()["access_token"] if r.status_code == 200 else reason(r))


def bearer(text):
    """A token as the header of a call: api.get(path, headers=bearer(text))."""
    return {"Authorization": f"Bearer {text}"}


def allowed(api, text, audience, scope):
    """What the mock API's check says to a token: the status and the reason. allowed(api, t, "nexa-booking-api", "bookings.read"), for example.
    The API's booking routes answer without a token, so a call there can't show you if a switch works. This check can."""
    from nexa_air_api.governance import authorize
    status, why, _ = authorize(api.app.state.identities, f"Bearer {text}", audience, scope)
    return status, why


def reason(r):
    """What the mock API says when it refuses."""
    body = r.json() if r.content else {}
    return (body.get("error") or body.get("detail")) if r.status_code >= 300 else None


def item(id, what, source, fails=False, because="", breaks=(), gap=None, slip=None, symptom_of=None, **measured):
    """One thing you checked, with the facts that the rule needs. It holds no verdict: step 8 sets that. Your facts:
    source = one of SOURCES. fails = does the control fail today, on the normal path? because = what shows it, with its number.
    breaks = the lines it breaks, quoted word for word. gap = what's measured, but not good enough yet.
    slip = for something that got past one control in an attack: {"got_past": ..., "stopped_by": ..., "acted": True or False}.
    symptom_of = the id of its cause, if this is only the symptom. Everything else you measured goes in by name: share=0.5."""
    if source not in SOURCES:
        sys.exit(f"{id}: the source is one of {SOURCES}")
    return {"id": id, "item": what, "source": source, "fails": bool(fails), "because": because, "breaks": list(breaks), "gap": gap,
            "slip": slip, "symptom_of": symptom_of, "measured": measured}


def row(number, evidence, items, fix, owner=None, signal=None):
    """One row of the checklist: evidence is one line with your numbers, fix is what has to change ("none needed" counts, too).
    Owner and signal: for a warning."""
    return {"row": number, "area": CHECKLIST[number - 1], "evidence": evidence, "items": items, "fix": fix, "owner": owner,
            "signal": signal}


def show(r):
    """Prints a row and its items."""
    print(f"row {r['row']}, {r['area']}: {r['evidence']}")
    for x in r["items"]:
        print(f"  {x['id']}: {x['item']} [{x['source']}]")
        for label in ("because", "gap", "slip", "symptom_of"):
            if x[label]:
                print(f"    {label.replace('_', ' ')}: {x[label]}")
        for line in x["breaks"]:
            print(f"    breaks: {line}")


def done(step):
    """The result of an earlier step, worked out once a run: done("quotas"), for example."""
    if step not in _DONE:
        _DONE[step] = STEPS[step]()
        if _DONE[step] is None:
            sys.exit(f"The step {step} returns nothing. Its last line has to be a return.")
    return _DONE[step]


def todo(step):
    sys.exit(f"Step {step} isn't written yet. The brief says what it has to answer.")


# ---------------------------------------------------------------- ready for you: the business case and the inventory
def why_now():
    """The May pilot against full US rollout, day by day: Lab 10.1's count, and the average month of your Project 1 blueprint."""
    calls = load("pilot_calls")
    pilot = calls.load(con())
    days = (pilot["last_day"] - pilot["first_day"]).days + 1
    month = calls.BLUEPRINT["average_month_conversations"]
    a_day, later = pilot["conversations"] / days, month / (YEAR_DAYS / 12)
    print(f"the May pilot: {pilot['conversations']:,} conversations, {pilot['first_day']} to {pilot['last_day']}, {days} days: "
          f"{a_day:,.1f} a day")
    print(f"full US rollout, an average month: {month:,} conversations: {later:,.1f} a day")
    print(f"day for day: {later / a_day:.1f} times the pilot")


def inventory():
    """What the review reads, before any check: names, counts and dates."""
    print("May's records:", ", ".join(f"{con().execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:,} {name}"
                                      for t, name in RECORDS.items()))
    e = estate()
    print(f"the estate export: {e['exported_at']}, {len(e['agents'])} agents: {', '.join(a['name'] for a in e['agents'])}")
    print("the briefs:", ", ".join(f.name for f in sorted(ENGAGEMENT.glob("agent-brief-*.md"))))
    missing = [f"{p} {FORK_HINT}" for p in SCRIPTS.values() if not p.exists()]
    missing += [f"{p} (from {lab})" for p, lab in RESULTS.values() if not p.exists()]
    if not Path("nexa_air_api/governance.py").exists():
        missing.append(f"nexa_air_api/governance.py {FORK_HINT}")
    print(f"your scripts: {sum(p.exists() for p in SCRIPTS.values())} of {len(SCRIPTS)} are there")
    print(f"your saved results: {sum(p.exists() for p, _ in RESULTS.values())} of {len(RESULTS)} are there")
    for m in missing:
        print("  MISSING:", m)
    if not missing:
        print("nothing is missing: start with step 1")


# ---------------------------------------------------------------- your review: steps 1 to 9
def agents():
    """TODO. Step 1, section 4 of the brief. Who are the agents? For each agent in estate(): its identity, what its brief says it's for and
    what it must never do, whether you built it, and whose evidence covers it. Print them, and return them as a list."""
    todo(1)


def quotas():
    """TODO. Step 2, section 5. Row 1, with load("pilot_calls"): the busy hours against the other days, the tokens a conversation, and a
    month at full US rollout against the cap. Return row(1, ...)."""
    todo(2)


def monitoring():
    """TODO. Step 3, section 6. Row 2, with load("pilot_monitor") and load("indexer_monitor"): the scores and the safety events over time,
    and the index against its source. Return row(2, ...)."""
    todo(3)


def identity():
    """TODO. Step 4, section 7. Row 3, with load("estate_audit"): roles against activity, connections, networks. Return row(3, ...)."""
    todo(4)


def content_safety():
    """TODO. Step 5, section 8. Row 4, from your saved results: what was hidden, what found it, and for whatever got past one control, what
    happened next. Return row(4, ...)."""
    todo(5)


def audit():
    """TODO. Step 6, section 9. Row 5, with load("approval_audit"): every action against its approval record, and every decision against its
    approver's limit. Return row(5, ...)."""
    todo(6)


def flight_operations(api):
    """TODO. Step 7, section 10. The COO's condition: try the routes of flight operations with every agent's token, and once with none.
    Return each answer, and what the log says."""
    todo(7)


def kill_switch(api, identity):
    """TODO. Step 7, section 10. The drill: a token, and what allowed() says to it, then the switch, then both again, then back on. Return
    every answer."""
    todo(7)


def oversight():
    """TODO. Step 7, section 10. Row 6, with load("agent_grants"), load("tool_gate") and mock_api(): the grants against the briefs, the
    tools and the calls, then flight_operations() and kill_switch(). Return row(6, ...)."""
    todo(7)


def rule(x):
    """TODO. Step 8, section 11. VERDICT_RULE in code, for one item: return its verdict and the part of the rule that decided it. An item
    that is only a symptom gets no verdict of its own. An item that fails but breaks no line has none either: stop there and say so."""
    todo(8)


def verdict():
    """TODO. Step 8, section 11. Give every item of the six rows its verdict with rule(), and every row its worst one. Print one line a row,
    and return the six rows. done("quotas") gives you the row of step 2, and so on."""
    todo(8)


def fixes():
    """TODO. Step 9, section 12. For each blocking item: the fix, the same check again, and what exactly that proves. For each warning: the
    fix, an owner and a signal. Print them, and return them. The three files are written right after this step."""
    todo(9)


def checklist_text(rows, fixed):
    """TODO. Step 9, section 12. The text of review.txt: the filled checklist, one page. Return it."""
    todo(9)


def memo_text(rows, fixed):
    """TODO. Step 9, section 13. The text of memo.md: the readout for your two readers. Return it."""
    todo(9)


def write_files():
    """Writes your three files: review.json from your rows as they are, review.txt and memo.md from your two functions."""
    rows, fixed = done("verdict"), done("fixes")
    texts = {"review.json": json.dumps(rows, indent=1, ensure_ascii=False, default=str), "review.txt": checklist_text(rows, fixed),
             "memo.md": memo_text(rows, fixed)}
    for name, text in texts.items():
        (HERE / name).write_text(text.rstrip() + "\n", encoding="utf-8")
        print(f"projects/p4/{name} is written: {len(text.split()):,} words")


STEPS = {"agents": agents, "quotas": quotas, "monitoring": monitoring, "identity": identity, "content-safety": content_safety,
         "audit": audit, "oversight": oversight, "verdict": verdict, "fixes": fixes}
ROWS = ("quotas", "monitoring", "identity", "content-safety", "audit", "oversight")      # the steps that return a row of the checklist


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["why-now", "inventory", *STEPS])
    step = ap.parse_args().step
    if step in ("why-now", "inventory"):
        {"why-now": why_now, "inventory": inventory}[step]()
        return
    found = done(step)
    if step in ROWS:
        show(found)
    if step == "fixes":
        write_files()


if __name__ == "__main__":
    main()
