"""Verify that your Nexa Air CSV files are identical to everyone else's.

Usage:
    python validate_data.py                          # checks Datasets
    python validate_data.py --data-dir path/to/folder

Compares row counts and SHA-256 checksums of every data file, and the checksum of every document
(images by their pixels), against reference_manifest.json (published for the default seed and scale).
Then checks that the travel and the messages agree in time: a round trip's return flies 2 to 9 days after
the outbound, and a message that names a flight and a date was sent after that flight landed (or, for a
question about a flight still to come, before it left).
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

SCRIPTS_DIR = Path(__file__).resolve().parent / "Nexa-Air-Data-Scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from nexa.db import DEFAULT_CSV_DIR  # noqa: E402
from nexa.fingerprint import document_fingerprints, file_fingerprint  # noqa: E402
from nexa.output import table_file  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_CSV_DIR)
    parser.add_argument("--reference", type=Path, default=SCRIPTS_DIR / "reference_manifest.json")
    args = parser.parse_args()

    if not args.data_dir.exists():
        sys.exit(f"Data folder not found: {args.data_dir}\nRun:  python generate_data.py")
    ref = json.loads(args.reference.read_text())
    local_manifest = args.data_dir / "manifest.json"
    if local_manifest.exists():
        local = json.loads(local_manifest.read_text())
        if (local.get("seed"), local.get("scale")) != (ref["seed"], ref["scale"]):
            print(f"WARNING: you generated seed={local.get('seed')}, scale={local.get('scale')}; "
                  f"the course uses seed={ref['seed']}, scale={ref['scale']}.")

    versions = dict(numpy=np.__version__, pandas=pd.__version__, duckdb=duckdb.__version__)
    for pkg, v in versions.items():
        if ref.get(pkg) and ref[pkg] != v:
            print(f"WARNING: {pkg} {v} installed, reference uses {ref[pkg]}. "
                  f"Run: pip install -r requirements.txt")

    failures = 0
    print(f"\n{'file':<28}{'rows':>12}  status")
    for name, exp in ref["tables"].items():
        path = args.data_dir / table_file(name)
        if not path.exists():
            failures += 1
            print(f"{table_file(name):<28}{'-':>12}  MISSING")
            continue
        got = file_fingerprint(path)
        if got == exp:
            status = "OK"
        else:
            failures += 1
            status = (f"MISMATCH (expected {exp['rows']:,} rows)" if got["rows"] != exp["rows"]
                      else "MISMATCH (content differs)")
        print(f"{table_file(name):<28}{got['rows']:>12,}  {status}")

    docs_ref = ref.get("documents", {})
    if docs_ref:
        got_docs = document_fingerprints(args.data_dir) if (args.data_dir / "documents").exists() else {}
        missing = sorted(set(docs_ref) - set(got_docs))
        differ = sorted(k for k in docs_ref if k in got_docs and got_docs[k] != docs_ref[k])
        status = "OK" if not missing and not differ else f"{len(missing)} missing, {len(differ)} differ"
        print(f"{'documents/':<28}{len(got_docs):>12,}  {status}")
        for k in (missing + differ)[:10]:
            print(f"    {k}")
        failures += len(missing) + len(differ)

    if failures:
        sys.exit(f"\n{failures} file(s) differ. Re-install requirements.txt and re-run generate_data.py "
                 f"with the default seed and scale.")
    if timing_checks(args.data_dir):
        sys.exit("\nThe travel and message times disagree (see above). Re-run generate_data.py.")
    print("\nAll files match. Your data is identical to everyone else's.")


MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
FLIGHT_DATE = re.compile(r"Nexa Air (\d+)\b.*?\b(?:on|del|du|am) ([A-Z][a-z]{2} \d{1,2}|\d{2}/\d{2})\b")
FLEW_TODAY = re.compile(r"(?:I flew|Volé en) Nexa Air (\d+) (?:into|a) .+? (?:today|hoy)")
CANCELED = re.compile(r"(?i)cancel|annul|gestrichen")
STILL_AHEAD = re.compile(r"legroom|on time|a tiempo|à l'heure|pünktlich|next morning|mañana siguiente|lendemain|"
                         r"nächsten Morgen")


def _printed(text, sent):
    """A printed 'Dec 22' or '22/12' as a date in the year nearest the message."""
    mm, dd = (MONTHS[text[:3]], int(text[4:])) if text[0].isalpha() else (int(text[3:]), int(text[:2]))
    return min((date(y, mm, dd) for y in (sent.year - 1, sent.year, sent.year + 1)), key=lambda d: abs(d - sent.date()))


def timing_checks(data_dir):
    """Round trips and messages against the flights table, in UTC. Returns the number of disagreements."""
    con = duckdb.connect()
    con.execute("SET TimeZone='UTC'")
    for t in ("flights", "booking_segments", "messages", "contacts"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_csv_auto('{(data_dir / table_file(t)).as_posix()}', "
                    f"header=true)")
    trips, off = con.execute("""
        WITH s AS (SELECT b.pnr, b.segment_no, f.origin, f.destination, f.flight_date, f.sched_dep_utc, f.sched_arr_utc
                   FROM booking_segments b JOIN flights f USING (flight_id))
        SELECT count(*), count(*) FILTER (WHERE r.flight_date - o.flight_date NOT BETWEEN 2 AND 9
                                          OR r.sched_dep_utc <= o.sched_arr_utc)
        FROM s o JOIN s r ON o.pnr = r.pnr AND o.segment_no = 1 AND r.segment_no = 2
                         AND o.origin = r.destination AND o.destination = r.origin""").fetchone()
    flights = {}
    for number, day, dep, arr, landed in con.execute(
            "SELECT flight_number, flight_date, sched_dep_utc, sched_arr_utc, actual_arr_utc FROM flights").fetchall():
        flights.setdefault(number, {})[day] = (dep, arr, landed)
    dated = wrong = today = wrong_today = 0
    sent_texts = con.execute("SELECT m.text, c.started_at FROM messages m JOIN contacts c USING (contact_id)").fetchall()
    for text, sent in sent_texts:
        m = FLEW_TODAY.search(text)
        if m:
            today += 1
            own = flights.get(int(m[1]), {}).values()
            wrong_today += not any(lnd is not None and lnd <= sent and (sent - arr).total_seconds() < 86400
                                   for dep, arr, lnd in own)
            continue
        m = FLIGHT_DATE.search(text)
        if not m or CANCELED.search(text):
            continue
        dated += 1
        f = flights.get(int(m[1]), {}).get(_printed(m[2], sent))
        if f is None:
            wrong += 1
        elif STILL_AHEAD.search(text):
            wrong += not f[0] > sent                    # a question about a flight still to come: it had not left
        else:
            wrong += not (f[2] is not None and f[2] <= sent)     # what happened on a flight: it had landed
    print(f"\n{'check':<62}{'count':>10}  status")
    for label, n, bad in (("round trips: return 2 to 9 days later, after the outbound", trips, off),
                          ("messages naming a flight and date: sent at a time that fits", dated, wrong),
                          ("'I flew ... today' messages: the flight had landed", today, wrong_today)):
        print(f"{label:<62}{n:>10,}  {'OK' if not bad else f'{bad:,} disagree'}")
    return off + wrong + wrong_today


if __name__ == "__main__":
    main()
