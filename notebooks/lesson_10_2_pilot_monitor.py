"""Lesson 10.2: monitor the May pilot's model calls and its continuous evaluation scores over time.

Run it from the root of your fork, after `python generate_data.py`. Lab 10.2 in Resources/ goes through it step by
step:

    python notebooks/lesson_10_2_pilot_monitor.py latency
    python notebooks/lesson_10_2_pilot_monitor.py errors
    python notebooks/lesson_10_2_pilot_monitor.py scores
    python notebooks/lesson_10_2_pilot_monitor.py overall
    python notebooks/lesson_10_2_pilot_monitor.py by_topic
    python notebooks/lesson_10_2_pilot_monitor.py drift_rule
    python notebooks/lesson_10_2_pilot_monitor.py drift_rule --sd 2 --days 1     # a touchier rule: what else fires?
    python notebooks/lesson_10_2_pilot_monitor.py fares_three
    python notebooks/lesson_10_2_pilot_monitor.py safety
    python notebooks/lesson_10_2_pilot_monitor.py safety_rate

pilot_calls has one row per model call of the pilot (3 to 30 May 2027, US web chat): the deployment it called, when
(UTC), tokens in and out, latency in milliseconds, the HTTP status and any safety flag. pilot_eval_scores has the
pilot's continuous evaluation: one score a day for each evaluator (groundedness, relevance, coherence, on a one to
five scale) and topic, with the number of responses that evaluator scored. Days of calls are read in US Central time, as in Lesson
10.1 (the conversion is written out in each query, so every laptop prints the same numbers whatever its own time
zone).

Drift: a topic's baseline is its first two weeks (3 to 16 May); its band is the baseline mean plus or minus three
standard deviations of the daily scores; a shift is three days in a row below the band. One bad day is noise. --sd and
--days change those two settings for overall, by_topic and drift_rule.

No Azure call here: this script only reads the generated data, so it costs nothing.
"""
import argparse
import json
import statistics as st
import sys

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

CENTRAL = "(ts_utc AT TIME ZONE 'America/Chicago')"  # a UTC instant read on a Central clock
BASELINE_END = "2027-05-16"                         # the first two weeks: 3 to 16 May
BAND_SD = 3                                          # band = baseline mean +/- 3 standard deviations
RUN_DAYS = 3                                         # three days in a row outside the band = a shift


def con():
    c = connect()
    c.execute("SET TimeZone='UTC'")  # connect() already does; said again because every date below depends on it
    return c


def rows(c, sql):
    return [dict(zip([d[0] for d in c.description], r)) for r in c.execute(sql).fetchall()]


# ---------------------------------------------------------------- latency (successful calls, with their tokens)
def latency(c):
    days = rows(c, f"""SELECT {CENTRAL}::DATE::VARCHAR AS day, deployment, COUNT(*) AS calls,
                              ROUND(QUANTILE_CONT(latency_ms, 0.5)) AS p50_ms, ROUND(QUANTILE_CONT(latency_ms, 0.95)) AS p95_ms,
                              ROUND(AVG(tokens_out), 1) AS tokens_out
                       FROM pilot_calls WHERE http_status = 200 GROUP BY ALL ORDER BY day, deployment""")
    month = rows(c, """SELECT deployment, COUNT(*) AS calls, ROUND(QUANTILE_CONT(latency_ms, 0.5)) AS p50_ms,
                              ROUND(QUANTILE_CONT(latency_ms, 0.95)) AS p95_ms, ROUND(AVG(tokens_out), 1) AS tokens_out
                       FROM pilot_calls WHERE http_status = 200 GROUP BY deployment ORDER BY deployment""")
    spread = {}
    for m in month:
        d = [x for x in days if x["deployment"] == m["deployment"]]
        spread[m["deployment"]] = {k: [min(x[k] for x in d), max(x[k] for x in d)] for k in ("p50_ms", "p95_ms", "tokens_out")}
    return {"days": len(days) // len(month), "month": month, "daily_range": spread, "by_day": days}


# ---------------------------------------------------------------- errors and throttles by day
def errors(c):
    days = rows(c, f"""SELECT {CENTRAL}::DATE::VARCHAR AS day, COUNT(*) AS calls, SUM((http_status <> 200)::INT) AS failed,
                              SUM((http_status = 429)::INT) AS throttled
                       FROM pilot_calls GROUP BY day ORDER BY day""")
    for d in days:
        d["failed_rate"] = round(d["failed"] / d["calls"], 4)
    codes = rows(c, "SELECT http_status, COUNT(*) AS calls FROM pilot_calls GROUP BY http_status ORDER BY http_status")
    worst = max(days, key=lambda d: d["failed_rate"])
    rest = [d for d in days if d["day"] != worst["day"]]
    return {"status_codes": codes, "worst_day": worst,
            "other_days_max_rate": max(d["failed_rate"] for d in rest),
            "other_days_rate": round(sum(d["failed"] for d in rest) / sum(d["calls"] for d in rest), 4), "by_day": days}


# ---------------------------------------------------------------- the continuous evaluation scores
def scores(c):
    t = rows(c, """SELECT COUNT(*) AS rows, COUNT(DISTINCT date) AS days, MIN(date)::VARCHAR AS first_day,
                          MAX(date)::VARCHAR AS last_day, SUM(sample_n) AS evaluator_results,
                          MIN(sample_n) AS min_n, MAX(sample_n) AS max_n
                   FROM pilot_eval_scores""")[0]
    t["evaluators"] = [r["evaluator"] for r in rows(c, "SELECT DISTINCT evaluator FROM pilot_eval_scores ORDER BY 1")]
    t["topics"] = [r["topic"] for r in rows(c, "SELECT DISTINCT topic FROM pilot_eval_scores ORDER BY 1")]
    t["first_rows"] = rows(c, """SELECT date::VARCHAR AS date, evaluator, topic, score, sample_n FROM pilot_eval_scores
                                 ORDER BY date, evaluator, topic LIMIT 4""")
    return t


def _series(c, where):
    return rows(c, f"""SELECT date::VARCHAR AS day, ROUND(SUM(score * sample_n) / SUM(sample_n), 4) AS score,
                              SUM(sample_n) AS n
                       FROM pilot_eval_scores WHERE {where} GROUP BY day ORDER BY day""")


def band(series, width=BAND_SD, run=RUN_DAYS):
    """Baseline mean and its band from the first two weeks; the days outside it; the first run of `run` days."""
    base = [d["score"] for d in series if d["day"] <= BASELINE_END]
    mean, sd = st.mean(base), st.stdev(base)
    low, high = mean - width * sd, mean + width * sd
    below = [d["day"] for d in series if d["score"] < low]
    streak, fires = 0, None
    for d in series:
        streak = streak + 1 if d["score"] < low else 0
        if streak == run and fires is None:
            fires = d["day"]
    first = None
    if fires:  # the first day of the run that fired
        i = [d["day"] for d in series].index(fires)
        first = series[i - run + 1]["day"]
    after = [d["score"] for d in series if d["day"] > BASELINE_END]
    return {"baseline_mean": round(mean, 3), "baseline_sd": round(sd, 3), "band_low": round(low, 3),
            "band_high": round(high, 3), "baseline_days": len(base), "days_below": len(below),
            "single_days_below_before": [x for x in below if x <= BASELINE_END],
            "shift_starts": first, "rule_fires": fires,
            "mean_after": round(st.mean(after), 3) if after else None}


# ---------------------------------------------------------------- groundedness, all topics together
def overall(c, width=BAND_SD, run=RUN_DAYS):
    s = _series(c, "evaluator = 'groundedness'")
    b = band(s, width, run)
    inside_after = [d["day"] for d in s if d["day"] > BASELINE_END and d["score"] >= b["band_low"]]
    return {**b, "range_all_month": [min(d["score"] for d in s), max(d["score"] for d in s)],
            "days_inside_band_after": inside_after, "by_day": s}


# ---------------------------------------------------------------- groundedness, topic by topic
def by_topic(c, width=BAND_SD, run=RUN_DAYS):
    topics = [r["topic"] for r in rows(c, "SELECT DISTINCT topic FROM pilot_eval_scores ORDER BY 1")]
    out = {}
    for t in topics:
        s = _series(c, f"evaluator = 'groundedness' AND topic = '{t}'")
        out[t] = {**band(s, width, run), "by_day": s}
    return out


def drift_rule(c, width=BAND_SD, run=RUN_DAYS):
    bt = by_topic(c, width, run)
    return {"baseline": f"2027-05-03 to {BASELINE_END}", "band": f"mean +/- {width:g} sd", "run_days": run,
            "topics": {t: {k: v for k, v in b.items() if k != "by_day"} for t, b in bt.items()},
            "shifted": [t for t, b in bt.items() if b["rule_fires"]]}


# ---------------------------------------------------------------- the three evaluators on fares
def fares_three(c, shift_day="2027-05-17"):
    out = {}
    for e in ("groundedness", "relevance", "coherence"):
        r = rows(c, f"""SELECT ROUND(AVG(score) FILTER (WHERE date < DATE '{shift_day}'), 2) AS before,
                               ROUND(AVG(score) FILTER (WHERE date >= DATE '{shift_day}'), 2) AS from_shift
                        FROM pilot_eval_scores WHERE topic = 'fares' AND evaluator = '{e}'""")[0]
        out[e] = {**r, "change": round(r["from_shift"] - r["before"], 2)}
    return out


def first_day(c):
    f = by_topic(c)["fares"]
    return {"topic": "fares", "first_day_below_band": f["shift_starts"], "rule_fires": f["rule_fires"],
            "band_low": f["band_low"], "score_that_day": next(d["score"] for d in f["by_day"] if d["day"] == f["shift_starts"])}


# ---------------------------------------------------------------- safety events
def safety(c):
    kinds = rows(c, """SELECT safety_flags AS kind, COUNT(*) AS calls FROM pilot_calls
                       WHERE safety_flags IS NOT NULL AND safety_flags <> '' GROUP BY kind ORDER BY calls DESC, kind""")
    days = rows(c, f"""SELECT {CENTRAL}::DATE::VARCHAR AS day, COUNT(*) AS calls,
                              COUNT(*) FILTER (WHERE safety_flags IN ('jailbreak', 'indirect_attack')) AS prompt_shields,
                              COUNT(*) FILTER (WHERE safety_flags IN ('hate_low', 'self_harm_low')) AS content_filter
                       FROM pilot_calls GROUP BY day ORDER BY day""")
    total = sum(k["calls"] for k in kinds)
    answered = rows(c, """SELECT COUNT(*) AS n FROM pilot_calls WHERE safety_flags IS NOT NULL AND safety_flags <> ''
                          AND http_status = 200 AND tokens_out > 0""")[0]["n"]   # flagged, and answered anyway
    counts = [d["prompt_shields"] + d["content_filter"] for d in days]
    return {"kinds": kinds, "flagged_calls": total, "answered": answered, "per_day_min": min(counts), "per_day_max": max(counts),
            "busiest_count_day": days[counts.index(max(counts))]["day"], "by_day": days}


def safety_rate(c):
    days = safety(c)["by_day"]
    for d in days:
        d["events"] = d["prompt_shields"] + d["content_filter"]
        d["per_1000"] = round(1000 * d["events"] / d["calls"], 2)
    base = [d["per_1000"] for d in days if d["day"] <= BASELINE_END]
    mean, sd = st.mean(base), st.stdev(base)
    busiest = max(days, key=lambda d: d["calls"])
    top_rate = max(days, key=lambda d: d["per_1000"])
    return {"month_per_1000": round(1000 * sum(d["events"] for d in days) / sum(d["calls"] for d in days), 2),
            "baseline_mean": round(mean, 2), "baseline_sd": round(sd, 2), "band_high": round(mean + BAND_SD * sd, 2),
            "days_above_band": [d["day"] for d in days if d["per_1000"] > mean + BAND_SD * sd],
            "busiest_day": {k: busiest[k] for k in ("day", "calls", "events", "per_1000")},
            "highest_rate_day": {k: top_rate[k] for k in ("day", "calls", "events", "per_1000")}, "by_day": days}


STEPS = {f.__name__: f for f in (latency, errors, scores, overall, by_topic, drift_rule, fares_three, first_day,
                                 safety, safety_rate)}
RULE_STEPS = ("overall", "by_topic", "drift_rule")     # the steps that use the band and its run of days

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=list(STEPS))
    ap.add_argument("--sd", type=float, default=BAND_SD, help=f"the band's width in standard deviations (default {BAND_SD})")
    ap.add_argument("--days", type=int, default=RUN_DAYS, help=f"days in a row below the band = a shift (default {RUN_DAYS})")
    a = ap.parse_args()
    if a.sd <= 0 or a.days < 1:
        ap.error("--sd must be more than 0, and --days at least 1")
    if (a.sd, a.days) != (BAND_SD, RUN_DAYS) and a.step not in RULE_STEPS:
        ap.error(f"--sd and --days only change {', '.join(RULE_STEPS)}")
    out = STEPS[a.step](con(), a.sd, a.days) if a.step in RULE_STEPS else STEPS[a.step](con())
    if isinstance(out, dict):
        out = {k: v for k, v in out.items() if k != "by_day"}
        if a.step == "by_topic":
            out = {t: {k: v for k, v in b.items() if k != "by_day"} for t, b in out.items()}
    print(json.dumps(out, indent=1, default=str))
