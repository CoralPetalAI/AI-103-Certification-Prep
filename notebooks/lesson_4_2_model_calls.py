"""Lesson 4.2: consume the models deployed in your Foundry project from Python: structured outputs, streaming,
usage fields, an image input, and the same task on large, small and code models.

Run it from the root of your fork, after `python generate_data.py`, with your project's endpoint in the environment
variable FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1) and the deployment you name:

    python notebooks/lesson_4_2_model_calls.py structured --effort none --save structured_none.json
    python notebooks/lesson_4_2_model_calls.py structured --effort low --save structured_low.json
    python notebooks/lesson_4_2_model_calls.py stream --save stream.json
    python notebooks/lesson_4_2_model_calls.py board --png board.png --save board.json
    python notebooks/lesson_4_2_model_calls.py structured --deployment gpt-5.4-nano --save structured_nano.json
    python notebooks/lesson_4_2_model_calls.py code --save code.json

structured: twenty traveler messages from the storm week (the first five in each of English, Spanish, French and
German), each turned into JSON that must follow a schema (topic, flight number, booking reference, language), checked
against the data. stream: one message streamed, timing the first words and the whole answer. board: a departures
board for Kansas City drawn from the flights table, read by the model from the image at low and high detail, its
canceled flights checked against the data. code: a model writes one SQL query over the flights table; the script runs it
and checks its answer against a query of our own. Keyless (Lesson 4.1). Every run on gpt-5.4-mini costs a cent or less.
Another model needs a deployment first, with a low quota: name it after --deployment, and delete it after the lab.
Lab 4.2 in Resources/ walks you through it.
"""
import argparse
import base64
import io
import json
import os
import re
import sys
import time

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

TOPICS = ["rebooking and changes", "refunds and credits", "baggage", "booking help and seats", "loyalty and account",
          "flight status and disruption information", "special assistance", "compensation claims", "other"]
SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "enum": TOPICS},
        "flight_number": {"type": ["integer", "null"], "description": "the Nexa Air flight number, or null"},
        "booking_reference": {"type": ["string", "null"], "description": "the six-character booking reference, or null"},
        "language": {"type": "string", "enum": ["en", "es", "fr", "de"]},
    },
    "required": ["topic", "flight_number", "booking_reference", "language"],
    "additionalProperties": False,
}
INSTRUCTIONS = ("You sort messages from Nexa Air travelers for advisors. Return the topic, the Nexa Air flight number "
                "the traveler names (or null), their booking reference (or null) and the message's language.")
MESSAGES = """
SELECT m.message_id, m.language, c.topic, m.text
FROM messages m JOIN contacts c USING (contact_id)
WHERE c.started_at >= '2026-12-21' AND c.started_at < '2026-12-28'
QUALIFY ROW_NUMBER() OVER (PARTITION BY m.language ORDER BY c.started_at, m.message_id) <= 5
ORDER BY CASE m.language WHEN 'en' THEN 1 WHEN 'es' THEN 2 WHEN 'fr' THEN 3 ELSE 4 END, c.started_at"""
BOARD = """
SELECT flight_number, destination, strftime(timezone('America/Chicago', sched_dep_utc), '%H:%M') AS departs, status
FROM flights
WHERE origin = 'MCI' AND sched_dep_utc >= '2026-12-22 14:00:00+00' AND sched_dep_utc < '2026-12-22 20:00:00+00'
ORDER BY sched_dep_utc LIMIT 16"""


def project_client():
    return AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())


def usage(r):
    u = r.usage
    return {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
            "reasoning_tokens": u.output_tokens_details.reasoning_tokens,
            "cached_tokens": u.input_tokens_details.cached_tokens}


def truth(text):
    f = re.search(r"Nexa Air (\d+)", text)
    b = re.search(r"\b(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b", text)  # booking references: six capitals or digits
    return (int(f[1]) if f else None), (b[0] if b else None)


def structured(client, deployment, effort):
    with connect() as con:
        rows = con.sql(MESSAGES).fetchall()
    calls = []
    for message_id, language, topic, text in rows:
        start = time.perf_counter()
        r = client.responses.create(
            model=deployment, instructions=INSTRUCTIONS, input=text, reasoning={"effort": effort},
            text={"format": {"type": "json_schema", "name": "traveler_message", "strict": True, "schema": SCHEMA}})
        seconds = round(time.perf_counter() - start, 3)
        answer = json.loads(r.output_text)  # strict structured outputs: always parses, always matches the schema
        flight, booking = truth(text)
        calls.append({"message_id": message_id, "seconds": seconds, "answer": answer, **usage(r),
                      "truth": {"topic": topic, "flight_number": flight, "booking_reference": booking,
                                "language": language}})
    return {"deployment": deployment, "effort": effort, "calls": calls, "summary": summarize(calls)}


def summarize(calls):
    ok = lambda k: sum(c["answer"][k] == c["truth"][k] for c in calls)  # noqa: E731
    return {"messages": len(calls), "topic_ok": ok("topic"), "flight_ok": ok("flight_number"),
            "booking_ok": ok("booking_reference"), "language_ok": ok("language"),
            "input_tokens": sum(c["input_tokens"] for c in calls), "output_tokens": sum(c["output_tokens"] for c in calls),
            "reasoning_tokens": sum(c["reasoning_tokens"] for c in calls),
            "seconds": round(sum(c["seconds"] for c in calls), 2)}


def rescore(path):
    """Re-check a saved structured run against the data (the answers stay as the model gave them)."""
    with open(path, encoding="utf-8") as f:
        run = json.load(f)
    with connect() as con:
        rows = {r[0]: r for r in con.sql(MESSAGES).fetchall()}
    for c in run["calls"]:
        _, language, topic, text = rows[c["message_id"]]
        flight, booking = truth(text)
        c["truth"] = {"topic": topic, "flight_number": flight, "booking_reference": booking, "language": language}
    run["summary"] = summarize(run["calls"])
    return run


def stream(client, deployment):
    with connect() as con:
        message_id, _, _, text = con.sql(MESSAGES).fetchone()
    client.responses.create(model=deployment, input="ok", max_output_tokens=16, reasoning={"effort": "none"})  # sign in first, so the timing is the model's
    start, first, parts, final = time.perf_counter(), None, [], None
    events = client.responses.create(model=deployment, input=text, stream=True, reasoning={"effort": "none"},
                                     instructions="You are a Nexa Air advisor. Reply to this traveler in three short sentences.")
    for event in events:
        if event.type == "response.output_text.delta":
            first = first or time.perf_counter()
            parts.append(event.delta)
        elif event.type in ("response.completed", "response.incomplete"):
            final = event.response  # both carry the usage
            if event.type == "response.incomplete":  # cut off by the content filter or the token limit
                print(f"incomplete: {event.response.incomplete_details.reason}")
        elif event.type == "response.failed":
            raise RuntimeError(event.response.error)
        elif event.type == "error":
            raise RuntimeError(event)  # a mid-stream error arrives as an event, with HTTP 200
    done = time.perf_counter()
    return {"deployment": deployment, "message_id": message_id, "text": "".join(parts), "deltas": len(parts),
            "first_text_s": round(first - start, 3) if first else None, "total_s": round(done - start, 3), **usage(final)}


def board_png():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with connect() as con:
        rows = con.sql(BOARD).fetchall()
    fig, ax = plt.subplots(figsize=(7, 0.42 * len(rows) + 1.2), dpi=110)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.text(0, 1.0, "nexa air   Kansas City (MCI) departures   Tue 22 Dec 2026", color="#2E3440", fontsize=12,
            fontweight="bold", transform=ax.transAxes, va="bottom")
    cells = [[f"Nexa Air {n}", d, t, s.upper()] for n, d, t, s in rows]
    table = ax.table(cellText=cells, colLabels=["Flight", "To", "Departs (CT)", "Status"], loc="upper left",
                     cellLoc="left", colLoc="left", bbox=[0, 0, 1, 0.97])
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#D8DEE9")
        if r == 0:
            cell.set_facecolor("#2E3440"); cell.get_text().set_color("white")
        elif c == 3 and cells[r - 1][3] == "CANCELED":
            cell.get_text().set_color("#C8743A")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue(), rows


def board(client, deployment, png_path):
    png, rows = board_png()
    if png_path:
        with open(png_path, "wb") as f:
            f.write(png)
    url = "data:image/png;base64," + base64.b64encode(png).decode()
    schema = {"type": "object", "additionalProperties": False, "required": ["canceled"],
              "properties": {"canceled": {"type": "array", "items": {"type": "integer"}}}}
    runs = {}
    for detail in ("low", "high"):
        r = client.responses.create(
            model=deployment, reasoning={"effort": "none"},
            input=[{"role": "user", "content": [
                {"type": "input_text", "text": "A traveler sent this photo of a departures board. "
                                               "List the flight numbers shown as canceled."},
                {"type": "input_image", "image_url": url, "detail": detail}]}],
            text={"format": {"type": "json_schema", "name": "board", "strict": True, "schema": schema}})
        got = sorted(json.loads(r.output_text)["canceled"])
        runs[detail] = {"canceled": got, **usage(r)}
    truth_canceled = sorted(n for n, _, _, s in rows if s == "canceled")
    return {"deployment": deployment, "flights_shown": len(rows), "truth_canceled": truth_canceled, "runs": runs}


CODE_TASK = ("Write one DuckDB SQL query over a table flights(flight_number, flight_date, origin, destination, status) "
             "that returns, for each of the airports MCI and CMH, the number of departures on 2026-12-22 whose status "
             "is 'canceled'. Columns: origin, canceled. Return only the SQL, no explanation.")
CHECK = """SELECT origin, COUNT(*) AS canceled FROM flights WHERE flight_date = '2026-12-22' AND status = 'canceled'
AND origin IN ('MCI', 'CMH') GROUP BY origin ORDER BY origin"""


def code(client, deployment):
    r = client.responses.create(model=deployment, input=CODE_TASK)  # codex models: Responses API only
    sql = re.sub(r"^```\w*\n|```$", "", r.output_text.strip(), flags=re.M).strip()
    with connect() as con:
        got = sorted(con.sql(sql).fetchall())
        want = sorted(con.sql(CHECK).fetchall())
    return {"deployment": deployment, "sql": sql, "result": got, "expected": want, "match": got == want, **usage(r)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["structured", "stream", "board", "code", "rescore"])
    ap.add_argument("--run", help="rescore: the saved structured run to re-check")
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--effort", default="none", choices=["none", "low", "medium", "high"])
    ap.add_argument("--png", help="also save the departures board image")
    ap.add_argument("--save")
    a = ap.parse_args()
    if a.task == "rescore":
        run = rescore(a.run)
        print(json.dumps(run["summary"]))
        with open(a.save or a.run, "w", encoding="utf-8") as f:
            json.dump(run, f, indent=1, ensure_ascii=False)
            f.write("\n")
        return
    with project_client() as project:
        client = project.get_openai_client()
        if a.task == "structured":
            run = structured(client, a.deployment, a.effort)
            print(json.dumps(run["summary"]))
        elif a.task == "stream":
            run = stream(client, a.deployment)
            print(run["text"])
            print(f"first text after {run['first_text_s']} s, done after {run['total_s']} s, {run['deltas']} pieces")
        elif a.task == "board":
            run = board(client, a.deployment, a.png)
            for detail, r in run["runs"].items():
                print(f"detail {detail}: canceled {r['canceled']} · {r['input_tokens']} tokens in")
            print(f"board shows {run['flights_shown']} flights; canceled in the data: {run['truth_canceled']}")
        else:
            run = code(client, a.deployment)
            print(run["sql"]); print(f"result {run['result']} · expected {run['expected']} · match {run['match']}")
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(run, f, indent=1, ensure_ascii=False, default=str)
            f.write("\n")


if __name__ == "__main__":
    main()
