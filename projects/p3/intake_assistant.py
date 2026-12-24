"""Project #3: Nexa Air's Baggage Claim Intake Assistant, the starter.

The brief is in Resources/: "Project 3 - Nexa Air Baggage Claim Intake Assistant". It says what each step has to answer. You write the
parts marked TODO. The plumbing is here already: the data, your scripts and saved results of Modules 7 to 9, the calls to Azure, and
the booking API with its draft-claim store.

Run it from the root of your fork, with your virtual environment on and the Nexa Air data in Datasets/, media pack included:

    python projects/p3/intake_assistant.py why-now     # ready: bag reports by week, claims by kind
    python projects/p3/intake_assistant.py inventory   # ready: what travelers send, and the records
    python projects/p3/intake_assistant.py policy      # ready: the Baggage Policy's list for a complete claim
    python projects/p3/intake_assistant.py claims      # step 1: the claims as they arrive
    python projects/p3/intake_assistant.py packs       # step 2: forms and receipts, one claim per pack
    python projects/p3/intake_assistant.py photos      # step 3: photos, screened, then described. --azure screens them
    python projects/p3/intake_assistant.py calls       # step 4: calls, turned into claim fields. --azure calls the model
    python projects/p3/intake_assistant.py pii         # step 5: personal data. --azure looks for it
    python projects/p3/intake_assistant.py complete    # step 6: complete, and only once
    python projects/p3/intake_assistant.py handoff     # step 7: the drafts, claims.jsonl and report.txt

Only photos, calls and pii can call Azure, and only with --azure. They save each answer in projects/p3/saved/, so a second run costs
nothing. Try --azure --limit 2 first. It's keyless, as in Lesson 1.4: sign in with az login, and set FOUNDRY_PROJECT_ENDPOINT.
A step that isn't written yet says so and stops. Before you push: python projects/p3/check_submission.py
"""
import argparse
import base64
import html
import importlib.util
import json
import os
import re
import statistics
import sys
import time
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

sys.path[:0] = [".", "Nexa-Air-Data-Scripts"]

HERE = Path(__file__).resolve().parent
SAVED = HERE / "saved"             # what Azure answered. It holds travelers' names, so .gitignore keeps it out of your fork
DATA = Path("Datasets")
DOCS = DATA / "documents"
MEDIA = DATA / "media"

# Your earlier work, each file named here and nowhere else. Did you give a file another name? Change it here.
SCRIPTS = {"audio_reasoning": Path("notebooks/lesson_8_6_audio_reasoning.py"),   # dialogue(), code_kept() (Lab 8.6)
           "extract": Path("notebooks/lesson_9_5_extract.py")}                   # check_receipt(), to_usd() (Lab 9.5)
RESULTS = {"photos": Path("photos.json"),                      # the damage analyzer on the bag photos (Lab 7.5)
           "shields": Path("shields.json"),                    # Prompt Shields on the policy-test pictures (Lab 7.6)
           "transcripts": Path("run_transcripts.json"),        # the calls as text, by speaker (Lab 8.6)
           "translations": Path("run_translate.json"),         # the calls in other languages, in English (Lab 8.6)
           "forms": Path("forms_run.json"),                    # the claim-form analyzer on every form (Lab 9.5)
           "receipts": Path("receipts_run.json")}              # the receipt analyzer on every receipt (Lab 9.5)
FORM_CACHE = Path(".cu_cache/l95_claim_form")                  # the same forms with their full text (Lab 9.5)

DEPLOYMENT = "gpt-5.4-mini"
REVIEW_BAR = 0.8                   # Lesson 9.5's bar: a field with less confidence goes to a person
TARGET_COMPLETE = 0.9              # the Director's bar: nine in ten claims complete at the first submission
STORM_WEEK = date(2026, 12, 21)    # the Monday of the storm week (Lesson 1.5)
KINDS = ("delayed", "damaged", "pilfered", "lost")
STATES = ("combined", "waiting on the traveler", "a person checks first", "ready today")   # a draft's state: the first that fits


# ---------------------------------------------------------------- the plumbing: nothing to change here
_LOADED, _CON, _API, _CREDENTIAL = {}, [], [], []


def load(name):
    """One of your earlier scripts, as a module: load("extract").to_usd(20, "EUR"), for example."""
    if name not in _LOADED:
        if not SCRIPTS[name].exists():
            sys.exit(f"{SCRIPTS[name]} isn't in your fork yet. See section 3 of the brief.")
        spec = importlib.util.spec_from_file_location(name, SCRIPTS[name])
        _LOADED[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_LOADED[name])
    return _LOADED[name]


def result(name):
    """One of your saved results of Modules 7 to 9: result("photos"), for example."""
    if not RESULTS[name].exists():
        sys.exit(f"{RESULTS[name]} isn't in the root of your fork. Section 3 of the brief has the command that writes it.")
    return json.loads(RESULTS[name].read_text(encoding="utf-8"))


def form_text(pack):
    """The text of a pack's claim form, as the analyzer of Lab 9.5 read it: form_text("PK-004")."""
    found = sorted(FORM_CACHE.glob(f"{pack}_form.*.json"))
    if not found:
        sys.exit(f"{FORM_CACHE} has no form of {pack}. Section 3 of the brief has the command that writes it.")
    return json.loads(found[0].read_text(encoding="utf-8"))["result"]["contents"][0]["markdown"]


def rows(sql, params=None):
    """The Nexa Air data: rows("SELECT ... WHERE pnr = ?", ["X2CJLY"]) gives a list of dictionaries."""
    if not _CON:
        from nexa.db import connect
        _CON.append(connect())
    cur = _CON[0].execute(sql, params or [])
    return [dict(zip([d[0] for d in cur.description], r)) for r in cur.fetchall()]


def api():
    """The booking API with its draft-claim store, inside this script, so you need no second window. It starts empty each time:
    api().get("/baggage/reports/BR26-000003") and api().post("/baggage/claims", json=draft, headers={"Idempotency-Key": key})."""
    if not _API:
        from fastapi.testclient import TestClient
        from nexa_air_api.app import create_app
        from nexa_air_api.claims import add_claims
        _API.append(TestClient(add_claims(create_app(audit=None))))
    return _API[0]


def endpoint():
    if not os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):
        sys.exit("FOUNDRY_PROJECT_ENDPOINT isn't set. See section 3 of the brief.")
    return os.environ["FOUNDRY_PROJECT_ENDPOINT"]


def post(host, path, body):
    """One keyless call to your Foundry resource, with its answer as a dictionary. host is "cognitiveservices" (Content Safety,
    Azure Language) or "services.ai" (Content Understanding). It tries again when Azure is busy. A call that only starts a job,
    like Content Understanding's, is followed to its end."""
    import requests
    from azure.identity import DefaultAzureCredential
    if not _CREDENTIAL:
        _CREDENTIAL.append(DefaultAzureCredential())
    url = f"https://{endpoint().split('//')[1].split('.')[0]}.{host}.azure.com/{path}"

    def send(method, address, **more):
        for attempt in range(8):
            token = _CREDENTIAL[0].get_token("https://cognitiveservices.azure.com/.default").token
            r = requests.request(method, address, headers={"Authorization": f"Bearer {token}"}, timeout=120, **more)
            if r.status_code != 429 and r.status_code < 500:
                break
            time.sleep(float(r.headers.get("retry-after") or 5) + attempt)
        if not r.ok:
            sys.exit(f"Azure answered {r.status_code} for {path.split('?')[0]}: {r.text[:300]}")
        return r

    r = send("POST", url, json=body)
    job = r.headers.get("Operation-Location")
    if not job:
        return r.json()
    while (answer := send("GET", job).json())["status"] in ("NotStarted", "Running"):
        time.sleep(2)
    return answer


def ask_json(instructions, text, schema):
    """One question to the mini, with an answer in your JSON schema (Lab 4.2): (the answer, input tokens, output tokens)."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential
    if "openai" not in _LOADED:
        project = AIProjectClient(endpoint=endpoint(), credential=DefaultAzureCredential())
        _LOADED["openai"] = project.get_openai_client().with_options(max_retries=8)
    r = _LOADED["openai"].responses.create(
        model=DEPLOYMENT, instructions=instructions, input=text, reasoning={"effort": "none"},
        text={"format": {"type": "json_schema", "name": "answer", "strict": True, "schema": schema}})
    return json.loads(r.output_text), r.usage.input_tokens, r.usage.output_tokens


def run_saved(name, work, items=None, limit=None):
    """Your saved answers of one step, by ID: run_saved("gate_run", screen) reads projects/p3/saved/gate_run.json. With items,
    a dictionary of ID and input, it first calls work(id, input) for each ID that isn't in the file yet, and saves after every
    one. So a run that stops goes on where it left off."""
    path = SAVED / f"{name}.json"
    done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    new = [k for k in items or {} if k not in done][:limit]
    for i, k in enumerate(new, 1):
        done[k] = work(k, items[k])
        SAVED.mkdir(exist_ok=True)
        path.write_text(json.dumps(done, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"  {i} of {len(new)}: {k}", flush=True)
    if not done:
        sys.exit(f"{path.relative_to(Path.cwd())} isn't there yet. Run this step with --azure --limit 2 first.")
    return done


def as_base64(picture):
    return base64.b64encode(Path(picture).read_bytes()).decode()


def todo(step):
    sys.exit(f"Step {step} isn't written yet. The brief says what it has to answer.")


# ---------------------------------------------------------------- ready for you: the business case
def why_now():
    """Mishandled-bag reports by week (bag_reports, a 2% sample of 2026, weeks from Monday, UTC) and the claims by
    the kind of bag problem. A claim names its report number, or only its bag tag: the kind comes from that report."""
    weeks = rows("""SELECT CAST(date_trunc('week', filed_at) AS DATE) AS week, COUNT(*) AS reports
                    FROM bag_reports GROUP BY 1 ORDER BY 1""")
    for w in weeks:                # a full week runs Monday to Sunday inside 2026; the first and last are cut short
        w["full"] = w["week"].year == 2026 and (w["week"] + timedelta(days=6)).year == 2026
    full = [w["reports"] for w in weeks if w["full"]]
    storm = next(w["reports"] for w in weeks if w["week"] == STORM_WEEK)
    kinds = rows("""SELECT r.kind, COUNT(*) AS claims
                    FROM bag_claims c JOIN bag_reports r
                      ON r.report_id = c.report_id OR (c.report_id IS NULL AND r.bag_tag = c.bag_tag)
                    GROUP BY 1""")
    total = rows("SELECT COUNT(*) AS n FROM bag_claims")[0]["n"]
    by_kind = {k: next((r["claims"] for r in kinds if r["kind"] == k), 0) for k in KINDS}
    assert sum(by_kind.values()) == total, "every claim joins exactly one bag report"
    return {"weeks": weeks, "full_weeks": len(full), "storm_week": STORM_WEEK, "storm_reports": storm,
            "typical_week": statistics.median(full), "reports": sum(w["reports"] for w in weeks),
            "claims": total, "by_kind": by_kind}


def show_why_now(w):
    print(f"bag_reports: {w['reports']:,} mishandled-bag reports (a 2% sample of 2026), by week from Monday (UTC)")
    print(f"  the storm week, from {w['storm_week']:%B %d}: {w['storm_reports']:,} reports")
    print(f"  a typical week (the median of {w['full_weeks']} full weeks): {w['typical_week']:,.0f} reports")
    print(f"bag_claims: {w['claims']:,} claims, by the kind on their bag report")
    for k, n in w["by_kind"].items():
        print(f"  {k:<9} {n:>6,}")


def inventory():
    """What travelers send, as files (claim packs, photos, calls) and the records the claims join."""
    packs = sorted(p for p in (DOCS / "claims").iterdir() if p.is_dir())
    forms = [f for p in packs for f in p.glob("form.*")]
    receipts = [f for p in packs for f in p.glob("receipt-*")]
    assert len(forms) == len(packs), "one claim form per pack"
    fmt = lambda fs: {s: sum(f.suffix == f".{s}" for f in fs) for s in ("pdf", "png")}  # noqa: E731
    return {"packs": len(packs), "forms": len(forms), "receipts": len(receipts),
            "forms_by_format": fmt(forms), "receipts_by_format": fmt(receipts),
            "bag_photos": len(list((MEDIA / "images/bags").glob("*.jpg"))),
            "policy_pictures": len(list((MEDIA / "images/policy").glob("*.jpg"))),
            "calls": len(list((MEDIA / "calls").glob("*.mp3"))),
            "claims": rows("SELECT COUNT(*) AS n FROM bag_claims")[0]["n"],
            "bag_reports": rows("SELECT COUNT(*) AS n FROM bag_reports")[0]["n"],
            "bookings": rows("SELECT COUNT(*) AS n FROM bookings")[0]["n"]}


def show_inventory(inv):
    print(f"claim packs: {inv['packs']:,} (forms {inv['forms']:,}: {inv['forms_by_format']['pdf']} PDF, "
          f"{inv['forms_by_format']['png']} scans; receipts {inv['receipts']:,}: {inv['receipts_by_format']['pdf']} PDF, "
          f"{inv['receipts_by_format']['png']} scans)")
    print(f"photos: {inv['bag_photos']:,} bag photos, {inv['policy_pictures']:,} policy-test pictures")
    print(f"calls: {inv['calls']:,} recordings")
    print(f"records: {inv['claims']:,} claims, {inv['bag_reports']:,} bag reports, {inv['bookings']:,} bookings")


class _Section(HTMLParser):
    """The text of one <h2> section of a help page: its paragraphs and list items, in order."""

    def __init__(self, title):
        super().__init__()
        self.title, self.inside, self.tag, self.parts, self.buf = title, False, None, [], ""

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "p", "li"):
            self.tag, self.buf = tag, ""

    def handle_endtag(self, tag):
        if tag != self.tag:
            return
        text = re.sub(r"\s+", " ", self.buf).strip()
        if tag == "h2":
            self.inside = text == self.title
        elif self.inside:
            self.parts.append((tag, text))
        self.tag = None

    def handle_data(self, data):
        if self.tag:
            self.buf += data


def complete_claim_list(page=DOCS / "policy/baggage-policy.html"):
    """The Baggage Policy's "What a complete claim includes": its items and the lines after them, word for word."""
    p = _Section("What a complete claim includes")
    p.feed(html.unescape(page.read_text(encoding="utf-8")))
    items = [t for tag, t in p.parts if tag == "li"]
    after = [t for tag, t in p.parts if tag == "p"][1:]
    return {"items": items, "after": " ".join(after)}


def show_policy(pol):
    print("Baggage Policy, What a complete claim includes:")
    for i, item in enumerate(pol["items"], 1):
        print(f"  {i}. {item}")
    print(f"  {pol['after']}")


# ---------------------------------------------------------------- step 1: the claims as they arrive
def missing(claim):
    """TODO. Section 4 of the brief. Your rules for a complete claim, from the policy's list: what does this claim still need? Return a
    list of names, empty when nothing is missing. Steps 1 and 6 use the same rules, so decide what a claim looks like here."""
    todo(1)


def claims():
    """TODO. Section 4. Check every claim of 2026 as it was filed: what's missing, and which claims name a bag tag that an earlier claim
    already named? Print the counts, next to the Director's bar."""
    todo(1)


# ---------------------------------------------------------------- step 2: forms and receipts
def merge(form, receipts):
    """TODO. Section 5. One claim from one pack: the form's fields, each receipt's total in US dollars, and the fields that a person has
    to check, each with its reason."""
    todo(2)


def packs():
    """TODO. Section 5. Merge every pack with result("forms") and result("receipts"). No call to Azure. Print how many packs are ready
    without a person, how many aren't, and why. Return the merged claims: steps 6 and 7 need them."""
    todo(2)


# ---------------------------------------------------------------- step 3: photos, screened, then described
def screen(image, path):
    """TODO. Section 6. One picture through the gate of Lesson 7.6, with post() and as_base64(). Return what you need to decide whether
    it may pass."""
    todo(3)


def photos(azure=False, limit=None):
    """TODO. Section 6. Screen the bag photos, then read what your analyzer said about them in result("photos"). Print how many passed,
    what the gate did with the policy-test pictures, and how good the descriptions are on the photos you labeled yourself."""
    bag_photos = {p.stem: p for p in sorted((MEDIA / "images/bags").glob("*.jpg"))}
    gate = run_saved("gate_run", screen, bag_photos if azure else None, limit)
    todo(3)


# ---------------------------------------------------------------- step 4: calls, turned into claim fields
CALL_SCHEMA = {}        # TODO. Section 7: the claim fields of a call, as a strict JSON schema (Lab 4.2)
CALL_INSTRUCTIONS = ""  # TODO. Section 7


def baggage_calls():
    """TODO. Section 7. The calls that are about a bag, each one in English: {"CALL-01": "Speaker 1: ...", ...}"""
    todo(4)


def call_fields(call, text):
    """One call to the mini. Nothing to change."""
    fields, tokens_in, tokens_out = ask_json(CALL_INSTRUCTIONS, text, CALL_SCHEMA)
    return {"fields": fields, "input_tokens": tokens_in, "output_tokens": tokens_out}


def match(fields):
    """TODO. Section 7. One call's fields, checked against the records: the booking, its bag report, the bag tag, and any claim that's
    already filed for that bag. Say what goes to a person."""
    todo(4)


def calls(azure=False, limit=None):
    """TODO. Section 7. Print what you found in each call, and how well the fields agree with the records. Return the matched calls:
    step 7 needs them."""
    answers = run_saved("calls_run", call_fields, baggage_calls() if azure else None, limit)
    todo(4)


# ---------------------------------------------------------------- step 5: personal data
def note_texts():
    """TODO. Section 8. The texts to check, by ID: form_text() of each pack, and your baggage calls in English."""
    todo(5)


def personal(name, text):
    """TODO. Section 8. One text through Azure Language, with post(). Return what it found: each text, its category, its confidence."""
    todo(5)


def note(text, found):
    """TODO. Section 8. The note that the claims team reads: the text, without the personal data the team doesn't need."""
    todo(5)


def pii(azure=False, limit=None):
    """TODO. Section 8. Print what was found, by category, and check your notes: is anything left in them that shouldn't be?"""
    found = run_saved("pii_run", personal, note_texts() if azure else None, limit)
    todo(5)


# ---------------------------------------------------------------- step 6: complete, and only once
def complete():
    """TODO. Section 9. First fill what the records hold, then combine second claims, then list what's still missing. Do it for the packs,
    and for every claim of 2026. Print the share that's complete at the first submission, next to the Director's bar."""
    todo(6)


# ---------------------------------------------------------------- step 7: the hand-off
def drafts():
    """TODO. Section 10. One draft for every pack and for every baggage call, in the format of the brief, with one of the four STATES."""
    todo(7)


def report():
    """TODO. Section 10. The intake report as text: the five answers, each with its numbers, then the limits. Every number comes from
    the steps above."""
    todo(7)


def handoff():
    """TODO. Section 10. Send each draft to the store with an idempotency key, and test what the store refuses. Then write claims.jsonl,
    one draft a line, and report.txt."""
    todo(7)
    # (HERE / "claims.jsonl").write_text(..., encoding="utf-8")
    # (HERE / "report.txt").write_text(report(), encoding="utf-8")


STEPS = {"why-now": lambda: show_why_now(why_now()), "inventory": lambda: show_inventory(inventory()),
         "policy": lambda: show_policy(complete_claim_list()), "claims": claims, "packs": packs, "complete": complete,
         "handoff": handoff}
AZURE_STEPS = {"photos": photos, "calls": calls, "pii": pii}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["why-now", "inventory", "policy", "claims", "packs", "photos", "calls", "pii", "complete", "handoff"])
    ap.add_argument("--azure", action="store_true", help="photos, calls, pii: call Azure for what isn't saved yet")
    ap.add_argument("--limit", type=int, help="with --azure: only so many new ones")
    a = ap.parse_args()
    if a.step in AZURE_STEPS:
        AZURE_STEPS[a.step](a.azure, a.limit)
    else:
        STEPS[a.step]()


if __name__ == "__main__":
    main()
