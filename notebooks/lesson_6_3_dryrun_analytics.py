"""Lesson 6.3: token analytics and a latency breakdown by step on the March 2027 dry run's traces.

    python notebooks/lesson_6_3_dryrun_analytics.py --save dryrun_analytics.json

dryrun_traces holds one span per step of the dry run (8 to 26 March 2027), shaped like the OpenTelemetry spans
Application Insights stores: a conversation (invoke_workflow) contains turns (invoke_agent), and each turn contains
model calls (chat, with gen_ai.usage.input_tokens and output_tokens) and tool calls (execute_tool, with
gen_ai.tool.name). The same questions you'd ask in KQL, asked here in SQL over the generated data:

- tokens: how many, input or output, and how they spread across conversations (the top 2% of conversations);
- by_turn: how much input each model call carries at turn 1, 5, 10 and 20, in the heaviest conversations and the rest;
- turn_latency and p95_breakdown: a turn's median and 95th percentile, and where the time goes in the slowest 5% of
  turns compared with all turns.

No model, no Azure. Lab 6.3 in Resources/ says what to look for.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

CONVERSATIONS = """
WITH conv AS (
  SELECT trace_id,
         SUM(COALESCE(attributes."gen_ai.usage.input_tokens", 0)) AS tin,
         SUM(COALESCE(attributes."gen_ai.usage.output_tokens", 0)) AS tout,
         COUNT(*) FILTER (WHERE name LIKE 'invoke_agent%') AS turns
  FROM dryrun_traces GROUP BY trace_id)
SELECT *, tin + tout AS tokens, ROW_NUMBER() OVER (ORDER BY tin + tout DESC) AS rnk, COUNT(*) OVER () AS n FROM conv"""
BY_TURN = """
WITH conv AS ({conversations}),
turn AS (SELECT trace_id, span_id, ROW_NUMBER() OVER (PARTITION BY trace_id ORDER BY start_utc) AS k
         FROM dryrun_traces WHERE name LIKE 'invoke_agent%')
SELECT c.rnk <= c.n * 0.02 AS heavy, t.k, ROUND(AVG(d.attributes."gen_ai.usage.input_tokens")) AS input_per_call
FROM dryrun_traces d JOIN turn t ON d.parent_id = t.span_id JOIN conv c ON c.trace_id = d.trace_id
WHERE d.name LIKE 'chat%' AND t.k IN (1, 5, 10, 20)
GROUP BY ALL ORDER BY heavy, k"""
TURN_STEPS = """
WITH turn AS (SELECT span_id, duration_ms FROM dryrun_traces WHERE name LIKE 'invoke_agent%'),
p AS (SELECT QUANTILE_CONT(duration_ms, 0.5) AS p50, QUANTILE_CONT(duration_ms, 0.95) AS p95 FROM turn),
slow AS (SELECT turn.* FROM turn, p WHERE duration_ms >= p95)
SELECT COALESCE(d.attributes."gen_ai.tool.name", d.attributes."gen_ai.operation.name") AS step,
       SUM(d.duration_ms) FILTER (WHERE d.parent_id IN (SELECT span_id FROM slow)) AS slow_ms,
       SUM(d.duration_ms) AS all_ms
FROM dryrun_traces d WHERE d.parent_id IN (SELECT span_id FROM turn)
GROUP BY step ORDER BY slow_ms DESC"""


def analytics():
    with connect() as con:
        conv = con.sql(CONVERSATIONS).fetchall()
        cols = [c[0] for c in con.sql(CONVERSATIONS).description]
        conv = [dict(zip(cols, r)) for r in conv]
        by_turn = con.sql(BY_TURN.format(conversations=CONVERSATIONS)).fetchall()
        p50, p95, turns = con.sql("""SELECT QUANTILE_CONT(duration_ms, 0.5), QUANTILE_CONT(duration_ms, 0.95), COUNT(*)
                                     FROM dryrun_traces WHERE name LIKE 'invoke_agent%'""").fetchone()
        steps = con.sql(TURN_STEPS).fetchall()
        slow_turns, slow_ms = con.sql("""WITH t AS (SELECT duration_ms FROM dryrun_traces WHERE name LIKE 'invoke_agent%')
            SELECT COUNT(*), SUM(duration_ms) FROM t WHERE duration_ms >= (SELECT QUANTILE_CONT(duration_ms, 0.95) FROM t)""").fetchone()
        all_turn_ms = con.sql("SELECT SUM(duration_ms) FROM dryrun_traces WHERE name LIKE 'invoke_agent%'").fetchone()[0]
    n = len(conv)
    top = [c for c in conv if c["rnk"] <= n * 0.02]
    total = sum(c["tokens"] for c in conv)
    tin = sum(c["tin"] for c in conv)
    rest = [c for c in conv if c["rnk"] > n * 0.02]
    by_step = {s: {"slow_ms": int(a or 0), "all_ms": int(b)} for s, a, b in steps}
    return {
        "tokens": {"conversations": n, "total": int(total), "input": int(tin), "output": int(total - tin),
                   "input_share": round(tin / total, 4)},
        "top_share": {"conversations": len(top), "share_of_conversations": round(len(top) / n, 4),
                      "share_of_tokens": round(sum(c["tokens"] for c in top) / total, 4),
                      "mean_tokens_top": round(sum(c["tokens"] for c in top) / len(top)),
                      "mean_tokens_rest": round(sum(c["tokens"] for c in rest) / len(rest)),
                      "turns_top_min": min(c["turns"] for c in top), "turns_top_max": max(c["turns"] for c in top),
                      "turns_median_all": sorted(c["turns"] for c in conv)[n // 2]},
        "by_turn": [{"heavy": bool(h), "turn": int(k), "input_per_call": int(v)} for h, k, v in by_turn],
        "turn_latency": {"turns": int(turns), "p50_ms": round(p50), "p95_ms": round(p95)},
        "p95_breakdown": {"slow_turns": int(slow_turns), "slow_turn_ms": int(slow_ms), "all_turn_ms": int(all_turn_ms),
                          "steps": by_step,
                          "options_share_slow": round(by_step["get_booking_options"]["slow_ms"] / slow_ms, 4),
                          "options_share_all": round(by_step["get_booking_options"]["all_ms"] / all_turn_ms, 4),
                          "chat_share_slow": round(by_step["chat"]["slow_ms"] / slow_ms, 4),
                          "chat_share_all": round(by_step["chat"]["all_ms"] / all_turn_ms, 4)},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save")
    a = ap.parse_args()
    result = analytics()
    if a.save:
        Path(a.save).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
