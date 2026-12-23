"""Lesson 2.2: run one task set on the models you've deployed, and compare capability, cost and latency.

The task: forty traveler messages (the first ten in each of English, Spanish, French and German), and for each one
a JSON answer with the flight number and the message's language. Capability = how many the model gets right
(checked against the message text and the data's language column); latency = seconds per call on your laptop's
clock; cost = the usage fields of each response at the list prices below.

Run it from the root of your fork, after `python generate_data.py`, Lesson 1.4's setup and your own deployments (setup
makes none; Lab 2.2 has the commands):

    python notebooks/lesson_2_2_model_compare.py --name <your Foundry resource> --deployments gpt-5.4-mini
    python notebooks/lesson_2_2_model_compare.py --name <your Foundry resource> --deployments gpt-5.4-mini gpt-5.4-nano

Keyless: it asks the Azure CLI for a Microsoft Entra ID token (Foundry User role, Lesson 1.4); no keys. Each run of
forty short messages costs a fraction of a cent on gpt-5.4-mini. Your latency and token counts will differ a little
from the lesson's: models aren't deterministic, and your network isn't ours.

Lab 2.2 in Resources/ walks you through it. Every run is saved in model_compare_<deployment>.json: keep the mini's file,
because Lesson 3.2 reads it.
"""
import argparse
import json
import re
import shutil
import ssl
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import certifi

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

TASK_SET = """
SELECT message_id, language, text FROM (
  SELECT *, row_number() OVER (PARTITION BY language ORDER BY message_id) AS rn FROM messages)
WHERE rn <= 10 ORDER BY language, message_id"""

INSTRUCTIONS = ("You read messages that travelers sent to Nexa Air. Reply with JSON only: "
                '{"flight_number": the digits of the Nexa Air flight number in the message, or null if there is none, '
                '"language": the ISO 639-1 code of the language the message is written in}.')

# List prices in US dollars per million tokens, East US 2, Data Zone Standard, read from the Azure Retail Prices API
# on 18 Dec 2026. Prices change: check your own price sheet before you decide. A deployment not listed here prints
# "no list price": add its row from your own price sheet.
PRICES = {
    "gpt-5.4": (2.75, 16.50),
    "gpt-5.4-mini": (0.825, 4.95),
    "gpt-5.4-nano": (0.22, 1.375),
}


# Python on a Mac can come without any certificates; certifi (in requirements.txt) brings them.
TLS = ssl.create_default_context()
TLS.load_verify_locations(certifi.where())


def az(*args):
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, *args, "-o", "tsv"], capture_output=True, text=True)
    if res.returncode:
        sys.exit(f"az {' '.join(args[:3])} failed:\n{res.stderr.strip()}")
    return res.stdout.strip()


def truth(text, language):
    m = re.search(r"Nexa Air (\d+)", text)
    return {"flight_number": m[1] if m else None, "language": language}


def call(endpoint, token, deployment, text):
    body = {"model": deployment, "messages": [{"role": "system", "content": INSTRUCTIONS},
                                              {"role": "user", "content": text}],
            "response_format": {"type": "json_object"}, "max_completion_tokens": 200}
    if deployment.startswith("gpt-5"):
        body["reasoning_effort"] = "none"  # an extraction task: no reasoning tokens to pay for
    req = urllib.request.Request(f"{endpoint}openai/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    retries = 0
    for attempt in range(8):
        start = time.perf_counter()  # a new clock for every try, so waiting doesn't count as latency
        try:
            with urllib.request.urlopen(req, timeout=60, context=TLS) as r:
                out = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 7:  # over your quota for now: wait as long as the service asks
                retries += 1
                time.sleep(float(e.headers.get("Retry-After") or 10))
                continue
            sys.exit(f"{deployment}: HTTP {e.code} {e.read().decode()[:300]}")
    seconds = time.perf_counter() - start
    usage = out["usage"]
    try:
        answer = json.loads(out["choices"][0]["message"]["content"])
    except (json.JSONDecodeError, TypeError):
        answer = {}
    return answer, usage["prompt_tokens"], usage["completion_tokens"], seconds, out.get("model"), retries


def run(group, name, deployment, rows):
    endpoint = az("cognitiveservices", "account", "show", "-g", group, "-n", name, "--query", "properties.endpoint")
    endpoint = endpoint.replace(".cognitiveservices.azure.com", ".openai.azure.com").rstrip("/") + "/"
    token = az("account", "get-access-token", "--resource", "https://cognitiveservices.azure.com", "--query", "accessToken")
    calls = []
    for mid, lang, text in rows:
        answer, p, c, s, model, retries = call(endpoint, token, deployment, text)
        t = truth(text, lang)
        got_flight = str(answer.get("flight_number")) if answer.get("flight_number") is not None else None
        calls.append({"message_id": mid, "answer": answer, "truth": t, "retries": retries,
                      "prompt_tokens": p, "completion_tokens": c, "seconds": round(s, 3),
                      "flight_ok": got_flight == t["flight_number"],
                      "language_ok": str(answer.get("language", "")).lower()[:2] == lang})
    return {"deployment": deployment, "model": model, "calls": calls}


def summarize(result):
    calls = result["calls"]
    p, c = sum(x["prompt_tokens"] for x in calls), sum(x["completion_tokens"] for x in calls)
    secs = [x["seconds"] for x in calls]
    pin, pout = PRICES.get(result["deployment"], (None, None))
    return {"deployment": result["deployment"], "messages": len(calls),
            "flight_ok": sum(x["flight_ok"] for x in calls), "language_ok": sum(x["language_ok"] for x in calls),
            "prompt_tokens": p, "completion_tokens": c,
            "median_seconds": round(statistics.median(secs), 3), "max_seconds": round(max(secs), 3),
            "retries": sum(x["retries"] for x in calls),
            "cost_usd": None if pin is None else round((p * pin + c * pout) / 1e6, 6)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--group", default="rg-ai103-lab")
    ap.add_argument("--name", required=True, help="your Foundry resource's name")
    ap.add_argument("--deployments", nargs="+", default=["gpt-5.4-mini"])
    ap.add_argument("--out", type=Path, default=Path("."))
    a = ap.parse_args()
    con = connect()
    rows = con.sql(TASK_SET).fetchall()
    for d in a.deployments:
        result = run(a.group, a.name, d, rows)
        result["summary"] = summarize(result)
        (a.out / f"model_compare_{d}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        s = result["summary"]
        cost = "no list price" if s["cost_usd"] is None else f"${s['cost_usd']:.4f}"
        print(f"{d:<20} flight {s['flight_ok']}/{s['messages']}  language {s['language_ok']}/{s['messages']}  "
              f"tokens {s['prompt_tokens']} in, {s['completion_tokens']} out  median {s['median_seconds']} s  {cost}")


if __name__ == "__main__":
    main()
