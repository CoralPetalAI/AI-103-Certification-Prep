"""Lesson 10.1: provoke a 429 on your own deployment, read it, and retry the right way.

Run it from the root of your fork, with your lab set up and gpt-5.4-mini deployed. Lab 10.1 in Resources/ goes through
it step by step. It reads one variable, FOUNDRY_PROJECT_ENDPOINT: the projectEndpoint that setup prints.

    python notebooks/lesson_10_1_throttle_demo.py headers --save throttle_run.json
    python notebooks/lesson_10_1_throttle_demo.py client --burst 60 --save throttle_run.json
    python notebooks/lesson_10_1_throttle_demo.py backoff --burst 60 --save throttle_run.json

headers sends short requests, fifteen at a time, with the library's retries turned off, until three have come back 429
(at most --burst), and prints what came back: how many were answered, how many got a 429, and the rate-limit headers
of an answered call and of a throttled one. client sends the same burst through a client with its default settings and
counts the retries it took on its own. backoff retries with backoff() below.
Every request is one short sentence with a cap of 16 output tokens and no reasoning: a hundred of them cost a
fraction of a cent.
"""
import argparse
import json
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import openai
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

SCOPE = "https://ai.azure.com/.default"  # the token audience Foundry expects
PROMPT = "Reply with one word: the capital of Texas."
KEEP = ("x-ratelimit-limit-requests", "x-ratelimit-limit-tokens", "x-ratelimit-remaining-requests",
        "x-ratelimit-remaining-tokens", "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens",
        "retry-after-ms", "retry-after", "x-ms-budget-cause")


def make_client(endpoint, max_retries):
    token = get_bearer_token_provider(DefaultAzureCredential(), SCOPE)  # keyless, as in Lesson 1.4
    token()  # sign in once now, so the burst isn't spread out by twenty sign-ins at the same moment
    return OpenAI(base_url=endpoint.rstrip("/") + "/openai/v1", api_key=token, max_retries=max_retries)


def rate_headers(headers):
    return {k: headers[k] for k in KEEP if k in headers}


def ask(client, deployment):
    """One short call. Returns the HTTP status, the rate-limit headers and the retries the library took."""
    start = time.perf_counter()
    try:
        raw = client.chat.completions.with_raw_response.create(
            model=deployment, messages=[{"role": "user", "content": PROMPT}],
            max_completion_tokens=16, reasoning_effort="none")
        usage = raw.parse().usage
        return {"status": raw.status_code, "headers": rate_headers(raw.headers), "retries": raw.retries_taken,
                "tokens": usage.prompt_tokens + usage.completion_tokens,
                "seconds": round(time.perf_counter() - start, 2)}
    except openai.APIStatusError as e:  # a 429 (or another error) once the library's own retries, if any, ran out
        return {"status": e.status_code, "headers": rate_headers(e.response.headers), "retries": client.max_retries,
                "tokens": 0, "seconds": round(time.perf_counter() - start, 2)}
    except openai.APIConnectionError as e:  # the request never got an answer (network, or too many open at once)
        return {"status": None, "headers": {}, "retries": client.max_retries, "tokens": 0,
                "seconds": round(time.perf_counter() - start, 2), "error": repr(e.__cause__ or e)[:200]}


def burst(n, fn, in_flight=15, stop_after=None):
    """Up to n calls, in_flight at a time, as fast as they come back: the pattern a stormy afternoon sends.

    stop_after=k stops sending once k calls came back 429: you've seen what you came for.
    """
    seen = []

    def one(_):
        if stop_after and len(seen) >= stop_after:
            return None  # not sent
        result = fn()
        if (result[0] if isinstance(result, tuple) else result)["status"] == 429:
            seen.append(1)
        return result

    with ThreadPoolExecutor(max_workers=in_flight) as pool:
        return [r for r in pool.map(one, range(n)) if r is not None]


def summary(calls):
    odd = sorted({c["status"] for c in calls} - {200, 429, None})
    if odd and not any(c["status"] in (200, 429) for c in calls):      # 404: no such deployment; 401 or 403: your role
        sys.exit(f"the service answered {odd}: check --deployment and your role on this resource")
    return {"sent": len(calls), "ok": sum(c["status"] == 200 for c in calls),
            "throttled": sum(c["status"] == 429 for c in calls),
            "retries": sum(c["retries"] for c in calls), "tokens": sum(c["tokens"] for c in calls)}


# ---------------------------------------------------------------- headers
def headers(endpoint, deployment, n):
    client = make_client(endpoint, max_retries=0)  # no retries: see every 429 the service sends
    calls = burst(n, lambda: ask(client, deployment), stop_after=3)
    s = summary(calls)
    ok = next((c for c in calls if c["status"] == 200), None)
    throttled = next((c for c in calls if c["status"] == 429), None)
    print(f"burst of {s['sent']}: {s['ok']} answered, {s['throttled']} throttled (429)")
    print("an answered call:", json.dumps(ok and ok["headers"], indent=1))
    print("a throttled call:", json.dumps(throttled and throttled["headers"], indent=1))
    return {"summary": s, "answered": ok, "throttled": throttled, "calls": calls}


# ---------------------------------------------------------------- client
def library_retries(endpoint, deployment, n):
    client = make_client(endpoint, max_retries=openai.DEFAULT_MAX_RETRIES)  # what you get when you set nothing
    print("the library's default max_retries:", client.max_retries)
    calls = burst(n, lambda: ask(client, deployment))
    s = summary(calls)
    print(f"burst of {s['sent']}: {s['ok']} answered after {s['retries']} retries the library took on its own; "
          f"{s['throttled']} still throttled")
    return {"default_max_retries": client.max_retries, "summary": s, "calls": calls}


# ---------------------------------------------------------------- backoff
def backoff(call, max_attempts=6, first_wait=1.0):
    """Retry a 429 with exponential backoff and jitter; wait what retry-after-ms asks for when it's there.

    Set the client's max_retries to 0 first, or every attempt here retries again inside the library.
    A cost control block (x-ms-budget-cause) isn't retried: it lasts until the budget resets.
    """
    wait, log = first_wait, []
    for attempt in range(1, max_attempts + 1):
        result = call()
        log.append({"attempt": attempt, "status": result["status"]})
        if result["status"] != 429 or "x-ms-budget-cause" in result["headers"] or attempt == max_attempts:
            return result, log
        asked = result["headers"].get("retry-after-ms")
        pause = int(asked) / 1000 if asked else wait * (1 + random.random() * 0.25)  # jitter: no stampede
        log[-1]["waited_s"] = round(pause, 2)
        time.sleep(pause)
        wait *= 2


def custom_retries(endpoint, deployment, n):
    client = make_client(endpoint, max_retries=0)
    runs = burst(n, lambda: backoff(lambda: ask(client, deployment)))
    calls = [r for r, _ in runs]
    logs = [log for _, log in runs]
    s = summary(calls)
    s["attempts"] = sum(len(log) for log in logs)
    s["max_attempts_used"] = max(len(log) for log in logs)
    print(f"burst of {s['sent']}: {s['ok']} answered, {s['attempts']} attempts in all, "
          f"at most {s['max_attempts_used']} for one request; {s['throttled']} gave up")
    return {"summary": s, "attempt_logs": logs, "calls": calls}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["headers", "client", "backoff"])
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--burst", type=int, default=120, help="at most this many requests, 15 in flight at a time")
    ap.add_argument("--save", help="add this step's run to a JSON file")
    a = ap.parse_args()
    endpoint = os.environ.get("FOUNDRY_PROJECT_ENDPOINT") or sys.exit("Set FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1).")
    step = {"headers": headers, "client": library_retries, "backoff": custom_retries}[a.step]
    out = step(endpoint, a.deployment, a.burst)
    out["ran_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out["deployment"] = a.deployment
    if a.save:
        saved = json.load(open(a.save)) if os.path.exists(a.save) else {}
        saved[a.step] = out
        with open(a.save, "w") as f:
            json.dump(saved, f, indent=1)


if __name__ == "__main__":
    main()
