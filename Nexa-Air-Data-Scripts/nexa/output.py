"""Write the generated tables as CSV files with DuckDB (same bytes on every platform)."""
import json

import duckdb

TABLE_ORDER = [  # the Data Plan's 28 tables (§3.1), in a fixed order
    "airports", "routes", "fleet", "flights", "disruption_events", "crew_members", "crew_duties", "travelers",
    "bookings", "booking_segments", "seat_inventory", "reprotections", "refunds", "compensation_decisions",
    "contact_volume_hourly", "contacts", "messages", "policy_search_pilot", "bag_reports", "bag_claims",
    "eval_policy_qa", "eval_disruption_cases", "search_relevance_labels", "dryrun_traces", "pilot_calls",
    "pilot_eval_scores", "indexer_runs", "approvals"]
JSONL_TABLES = {"dryrun_traces"}  # written as JSON Lines (OpenTelemetry-shaped spans), not CSV


def table_file(name):
    return f"{name}.jsonl" if name in JSONL_TABLES else f"{name}.csv"


def write_csv_files(tables, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    # Safety net: the data folder ignores itself, so it is never committed even if moved or renamed.
    (out_dir / ".gitignore").write_text("# Generated data: never commit to GitHub.\n*\n")
    for pattern in ("*.csv", "*.jsonl"):
        for old in out_dir.glob(pattern):
            old.unlink()
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = true")
    for name in TABLE_ORDER:
        if name in JSONL_TABLES:
            _write_jsonl(tables[name], out_dir / table_file(name))
            continue
        path = (out_dir / f"{name}.csv").as_posix().replace("'", "''")
        con.register("_df", tables[name])
        con.execute(f"COPY (SELECT * FROM _df) TO '{path}' (HEADER, DELIMITER ',')")
        con.unregister("_df")
    con.close()


def _write_jsonl(df, path):
    """One span per line: the OpenTelemetry GenAI attribute names Microsoft Foundry tracing uses."""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in df.itertuples(index=False):
            attrs = {"gen_ai.operation.name": r.name.split(" ")[0]}
            if r.tokens_in is not None and str(r.tokens_in) != "<NA>":
                attrs["gen_ai.usage.input_tokens"] = int(r.tokens_in)
                attrs["gen_ai.usage.output_tokens"] = int(r.tokens_out)
            if r.tool_name:
                attrs["gen_ai.tool.name"] = r.tool_name
            if r.failure_label:
                attrs["tester.note"] = r.failure_label
            f.write(json.dumps(dict(trace_id=r.trace_id, span_id=r.span_id, parent_id=r.parent_id or None, name=r.name,
                                    start_utc=r.start_utc, duration_ms=int(r.duration_ms), status=r.status,
                                    attributes=attrs), ensure_ascii=False) + "\n")
