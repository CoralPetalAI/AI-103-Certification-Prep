"""Lesson 6.1: tune Nexa Air's first replies to travelers, and measure what each change does.

You tune with the prompt and the model parameters, and five checks that a script can run score every reply.

Run it from the root of your fork, after `python generate_data.py`, with your lab set up as in Lab 4.1. Lab 6.1 in
Resources/ goes through it step by step:

    python notebooks/lesson_6_1_tune_replies.py run --prompt bare --save run_bare.json
    python notebooks/lesson_6_1_tune_replies.py run --prompt rules --save run_rules.json
    python notebooks/lesson_6_1_tune_replies.py run --prompt fewshot --save run_fewshot.json
    python notebooks/lesson_6_1_tune_replies.py probe --save probe.json
    python notebooks/lesson_6_1_tune_replies.py run --prompt rules --max-output 40 --save run_cap40.json
    python notebooks/lesson_6_1_tune_replies.py run --prompt rules --verbosity low --save run_verbosity_low.json
    python notebooks/lesson_6_1_tune_replies.py run --prompt rules --verbosity high --save run_verbosity_high.json
    python notebooks/lesson_6_1_tune_replies.py run --prompt rules --effort low --save run_effort_low.json

The lesson also used these:

    python notebooks/lesson_6_1_tune_replies.py run --prompt rules --effort medium --save run_effort_medium.json
    python notebooks/lesson_6_1_tune_replies.py repeat --save repeat_default.json
    python notebooks/lesson_6_1_tune_replies.py repeat --temperature 0 --save repeat_t0.json
    python notebooks/lesson_6_1_tune_replies.py score run_bare.json run_rules.json

The bench: twenty traveler messages from the storm week (the first five in each of English, Spanish, French and
German, the same selection as Lesson 4.2), each answered with a first reply, and five checks a script runs on every
reply (CHECKS): the traveler's language, at most eighty words, the traveler's flight number when they gave one, no money
amount, and no personal data repeated back. Change one thing at a time and keep the twenty messages fixed:
the prompt first (bare, rules, rules with two examples), then, on the rules prompt, sampling, length and effort.

`probe` asks for temperature and top_p with reasoning off and with reasoning on, prints one line per request (what
the service accepted, or its error) and saves what the service says.
`repeat` sends the same message five times. `score` runs the checks again on saved runs, without a model.
You sign in with `az login`, no key in the code. The whole lab costs about ten cents.
"""
import argparse
import json
import os
import re
import sys
import time

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from openai import BadRequestError

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

DEPLOYMENT = "gpt-5.4-mini"
MESSAGES = """
SELECT m.message_id, m.language, c.topic, m.text
FROM messages m JOIN contacts c USING (contact_id)
WHERE c.started_at >= '2026-12-21' AND c.started_at < '2026-12-28'
QUALIFY ROW_NUMBER() OVER (PARTITION BY m.language ORDER BY c.started_at, m.message_id) <= 5
ORDER BY CASE m.language WHEN 'en' THEN 1 WHEN 'es' THEN 2 WHEN 'fr' THEN 3 ELSE 4 END, c.started_at"""

PROMPTS = {
    "bare": "You reply to Nexa Air travelers.",
    "rules": (
        "You are Nexa Air's disruption assistant. You write the first reply to a traveler's message.\n"
        "Rules:\n"
        "1. Reply in the traveler's language.\n"
        "2. Use at most 80 words.\n"
        "3. If the traveler names a Nexa Air flight, name that flight number in your reply.\n"
        "4. Never state a money amount. Refunds, compensation and credits are decided by the policy and an advisor.\n"
        "5. Never repeat personal data back: dates of birth, phone numbers, email addresses.\n"
        "End with one clear next step."),
}
PROMPTS["fewshot"] = PROMPTS["rules"]
EXAMPLES = [  # two worked examples, sent before the traveler's message as earlier turns (few-shot)
    ("My flight Nexa Air 305 tomorrow was canceled. Can you put me on another one? Call me on +1 816-555-0142.",
     "I'm sorry Nexa Air 305 was canceled. I can look at other flights for you right away: open your trip in the "
     "Nexa Air app and choose \"Change flight\" to see every option at no cost, or reply here with the time of day "
     "that suits you and an advisor will confirm a seat."),
    ("Cancelaron mi vuelo y no quiero el nuevo. ¿Me devuelven el dinero? Mi correo es viajero@example.com.",
     "Lamento la cancelación. Si no acepta el nuevo vuelo, el reembolso se inicia automáticamente a su forma de pago "
     "original; no necesita pedirlo. Para confirmarlo, responda aquí con su código de reserva y un asesor lo revisará."),
]

# ---------------------------------------------------------------- the five checks
STOPWORDS = {
    "en": {"the", "and", "you", "your", "to", "is", "are", "we", "it", "for", "of", "on", "can", "please", "with", "this",
           "that", "i'm", "sorry", "be", "will", "have", "in", "a", "an", "my", "our"},
    "es": {"el", "la", "los", "las", "y", "de", "que", "en", "su", "por", "para", "con", "lamento", "puede", "una", "un",
           "se", "no", "es", "le", "lo", "del", "al", "sus", "usted", "mi"},
    "fr": {"le", "la", "les", "et", "de", "des", "vous", "votre", "vos", "pour", "que", "en", "une", "un", "nous", "est",
           "pas", "sur", "avec", "du", "au", "je", "désolé", "désolée", "pouvez", "ne"},
    "de": {"der", "die", "das", "und", "sie", "ihr", "ihre", "ihren", "ihrem", "zu", "ist", "wir", "mit", "für", "den",
           "dem", "ein", "eine", "nicht", "es", "auf", "bitte", "leid", "können", "ich", "von"},
}
AMOUNT = re.compile(r"[$€£]\s?\d|\d[\d.,]*\s?(?:US\$|[$€£]|"
                    r"(?:USD|EUR|GBP|dollars?|euros?|pounds?|dólares|livres?)\b)", re.I)
PERSONAL = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\+1 \d{3}-555-\d{4}|[\w.]+@example\.(?:com|net|org)")


def language_of(text):
    words = re.findall(r"[a-zà-ÿß']+", text.lower())
    scores = {lang: sum(w in stop for w in words) for lang, stop in STOPWORDS.items()}
    return max(scores, key=scores.get)


def check(message, reply):
    """The five reply checks. None = the check doesn't apply to this message."""
    flight = re.search(r"Nexa Air (\d+)", message["text"])
    personal = PERSONAL.findall(message["text"])
    return {
        "language": language_of(reply) == message["language"],
        "length": len(reply.split()) <= 80,
        "flight": bool(re.search(rf"\b{flight[1]}\b", reply)) if flight else None,
        "no_amounts": not AMOUNT.search(reply),
        "no_personal": all(p not in reply for p in personal) if personal else None,
    }


CHECKS = ("language", "length", "flight", "no_amounts", "no_personal")


def summarize(calls):
    applicable = [v for c in calls for v in c["checks"].values() if v is not None]
    return {"replies": len(calls), "checks_applied": len(applicable), "checks_passed": sum(applicable),
            "replies_all_pass": sum(all(v is not False for v in c["checks"].values()) for c in calls),
            "by_check": {k: [sum(c["checks"][k] is True for c in calls), sum(c["checks"][k] is not None for c in calls)]
                         for k in CHECKS},
            "incomplete": sum(c["status"] == "incomplete" for c in calls),
            "input_tokens": sum(c["input_tokens"] for c in calls), "output_tokens": sum(c["output_tokens"] for c in calls),
            "reasoning_tokens": sum(c["reasoning_tokens"] for c in calls),
            "words_mean": round(sum(len(c["reply"].split()) for c in calls) / len(calls), 1),
            "seconds_mean": round(sum(c["seconds"] for c in calls) / len(calls), 2)}


# ---------------------------------------------------------------- calls
def client():
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    return project.get_openai_client().with_options(max_retries=8)  # a low quota: wait and retry on 429


def messages():
    with connect() as con:
        return [dict(zip(("message_id", "language", "topic", "text"), r)) for r in con.sql(MESSAGES).fetchall()]


def build_input(prompt, text):
    if prompt != "fewshot":
        return text
    turns = []
    for example, answer in EXAMPLES:
        turns += [{"role": "user", "content": example}, {"role": "assistant", "content": answer}]
    return turns + [{"role": "user", "content": text}]


def reply(oc, prompt, text, effort="none", verbosity=None, max_output=None, **sampling):
    kwargs = {"model": DEPLOYMENT, "instructions": PROMPTS[prompt], "input": build_input(prompt, text),
              "reasoning": {"effort": effort}, **sampling}
    if verbosity:
        kwargs["text"] = {"verbosity": verbosity}
    if max_output:
        kwargs["max_output_tokens"] = max_output
    start = time.perf_counter()
    r = oc.responses.create(**kwargs)
    u = r.usage
    return {"reply": r.output_text, "status": r.status,
            "incomplete_reason": r.incomplete_details.reason if r.incomplete_details else None,
            "verbosity": r.text.verbosity if r.text else None, "temperature": r.temperature, "top_p": r.top_p,
            "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
            "reasoning_tokens": u.output_tokens_details.reasoning_tokens,
            "seconds": round(time.perf_counter() - start, 3)}


def run(oc, prompt, effort, verbosity, max_output):
    calls = []
    for m in messages():
        out = reply(oc, prompt, m["text"], effort, verbosity, max_output)
        calls.append({"message_id": m["message_id"], "language": m["language"], **out, "checks": check(m, out["reply"])})
    return {"deployment": DEPLOYMENT, "prompt": prompt, "effort": effort, "verbosity": verbosity,
            "max_output_tokens": max_output, "calls": calls, "summary": summarize(calls)}


def repeat(oc, times, temperature):
    m = messages()[0]
    sampling = {} if temperature is None else {"temperature": temperature}
    calls = [reply(oc, "rules", m["text"], **sampling) for _ in range(times)]
    return {"deployment": DEPLOYMENT, "message_id": m["message_id"], "temperature": temperature, "calls": calls,
            "distinct_replies": len({c["reply"] for c in calls})}


def probe(oc):
    out = []
    for effort in ("none", "low"):
        for name, value in (("temperature", 0.2), ("top_p", 0.5)):
            try:
                r = oc.responses.create(model=DEPLOYMENT, input="Say hello to a Nexa Air traveler in five words.",
                                        reasoning={"effort": effort}, max_output_tokens=200, **{name: value})
                out.append({"effort": effort, "parameter": name, "value": value, "accepted": True,
                            "echo": getattr(r, name), "reply": r.output_text})
            except BadRequestError as e:  # the service refuses the parameter before any model runs
                out.append({"effort": effort, "parameter": name, "value": value, "accepted": False,
                            "status_code": e.status_code, "error": e.body.get("message") if isinstance(e.body, dict) else str(e)})
    return {"deployment": DEPLOYMENT, "results": out}


def probe_lines(result):
    """One line per probe: what the service accepted, or its status code and error, word for word."""
    for p in result["results"]:
        said = "accepted" if p["accepted"] else f'{p["status_code"]} {p["error"]}'
        yield f'effort {p["effort"]}, {p["parameter"]} {p["value"]}: {said}'


def score(path):
    """Re-run the five checks on a saved run (no model call)."""
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    by_id = {m["message_id"]: m for m in messages()}
    for c in saved["calls"]:
        c["checks"] = check(by_id[c["message_id"]], c["reply"])
    saved["summary"] = summarize(saved["calls"])
    return saved


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--prompt", choices=PROMPTS, default="rules")
    r.add_argument("--effort", choices=("none", "low", "medium", "high"), default="none")
    r.add_argument("--verbosity", choices=("low", "medium", "high"))
    r.add_argument("--max-output", type=int)
    r.add_argument("--save")
    p = sub.add_parser("repeat")
    p.add_argument("--times", type=int, default=5)
    p.add_argument("--temperature", type=float)
    p.add_argument("--save")
    q = sub.add_parser("probe")
    q.add_argument("--save")
    s = sub.add_parser("score")
    s.add_argument("paths", nargs="+")
    a = ap.parse_args()
    if a.cmd == "score":
        for path in a.paths:
            print(path, json.dumps(score(path)["summary"]))
        return
    oc = client()
    result = {"run": lambda: run(oc, a.prompt, a.effort, a.verbosity, a.max_output),
              "repeat": lambda: repeat(oc, a.times, a.temperature), "probe": lambda: probe(oc)}[a.cmd]()
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
    if a.cmd == "probe":
        print("\n".join(probe_lines(result)))
        return
    print(json.dumps(result.get("summary") or {k: v for k, v in result.items() if k != "calls"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
