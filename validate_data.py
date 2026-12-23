"""Verify that your Nexa Air CSV files are identical to everyone else's.

Usage:
    Check Datasets:
        python validate_data.py
    Check another folder:
        python validate_data.py --data-dir path/to/folder

Compares row counts and SHA-256 checksums of every data file, and the checksum of every document
(images by their pixels), against reference_manifest.json (published for the default seed and scale), and the same
for the sample form. The media pack, once it is downloaded, is checked against media/media_public_manifest.json.
Then checks that the travel and the messages agree in time: a round trip's return flies 2 to 9 days after
the outbound, and a message that names a flight and a date was sent after that flight landed (or, for a
question about a flight still to come, before it left). Last, that what a message states about its booking
(a rebooking offer and its wait, a refund, a bag, when the traveler flies) agrees with that booking's records.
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
from nexa.fingerprint import document_fingerprints, file_fingerprint, sample_fingerprints  # noqa: E402
from nexa.media import load_manifest, media_status  # noqa: E402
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
    sample_failures = samples_check(args.data_dir, ref.get("samples", {}))
    media_failures = media_check(args.data_dir)

    if failures:
        sys.exit(f"\n{failures} file(s) differ. Re-install requirements.txt and re-run generate_data.py "
                 f"with the default seed and scale.")
    if sample_failures:
        sys.exit("\nThe sample form differs. Re-install requirements.txt, then run:  python generate_data.py --extras-only")
    if media_failures:
        sys.exit(f"\n{media_failures} media file(s) are missing or differ. Run:  python generate_data.py --extras-only")
    if timing_checks(args.data_dir):
        sys.exit("\nThe travel and message times disagree (see above). Re-run generate_data.py.")
    if record_checks(args.data_dir):
        sys.exit("\nSome messages disagree with their booking's records (see above). Re-run generate_data.py.")
    print("\nAll files match. Your data is identical to everyone else's.")


def samples_check(data_dir, expected):
    """The sample form, by its fingerprint. A form that was never drawn is a note, not a failure."""
    got = sample_fingerprints(data_dir)
    found = [k for k in expected if k in got]
    if not found:
        print(f"{'samples/':<28}{'-':>12}  not created yet, run:  python generate_data.py --extras-only")
        return 0
    differ = [k for k in found if got[k] != expected[k]]
    print(f"{'samples/':<28}{len(found):>12,}  {f'{len(differ)} differ' if differ else 'OK'}")
    for k in differ:
        print(f"    {k}")
    return len(differ)


def media_check(data_dir):
    """The media pack, by file checksum. A pack that was never downloaded is a note, not a failure."""
    total = len(load_manifest()["files"])
    missing, differ = media_status(data_dir)
    if len(missing) == total:
        print(f"{'media/':<28}{'-':>12}  not downloaded yet, run:  python generate_data.py --extras-only")
        return 0
    status = "OK" if not missing and not differ else f"{len(missing)} missing, {len(differ)} differ"
    print(f"{'media/':<28}{total - len(missing):>12,}  {status}")
    for k in (missing + differ)[:10]:
        print(f"    {k}")
    return len(missing) + len(differ)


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


# What a message states about its booking (data engine final, 19 Dec 2026), in its four languages
STATES = (
    ("two days", r"two days later|dos días después|deux jours plus tard|zwei Tage später"),
    ("rebooked", r"rebooking me so quickly|cambiarme tan rápido|replacé si vite|schnelle Umbuchung"),
    ("declined", r"don't want the new one|no quiero el nuevo|ne veux pas le nouveau|möchte den neuen nicht"),
    ("money back", r"money back|devolvieron el dinero|pas été remboursé|Geld immer noch nicht"),
    ("refunded", r"Got my refund|refund went to the card|recibí el reembolso|reçu mon remboursement|"
                 r"Erstattung ist angekommen"),
    ("tomorrow", r"I fly tomorrow"),
    ("cared", r"took such good care|cuidó muy bien|très bien occupée|toll um meinen Vater"),
    ("return", r"change my return from"),
    ("bag missing", r"didn't arrive in|no llegó a|n'est pas arrivée à|nicht in .+? angekommen"),
    ("bag back", r"bag just arrived|delivering my bag|maleta ya llegó|valise est arrivée|Koffer ist im Hotel"),
)
LABEL = {"two days": "'the new one leaves two days later': the offer", "rebooked": "'thanks for rebooking me': the offer",
         "declined": "'I don't want the new one': the offer", "money back": "'still no money back': offer not taken",
         "refunded": "'got my refund': an approved refund", "tomorrow": "'I fly tomorrow': a flight the next day",
         "cared": "'the team took care of my dad': flown, way back ahead",
         "return": "'change my return': a return still ahead", "bag missing": "'my bag didn't arrive': bag reports",
         "bag back": "'my bag arrived': bag reports"}


def record_checks(data_dir):
    """Messages that state something about the booking they name, against its records (reprotections, refunds,
    bag_reports, booking_segments, flights), in UTC. A booking outside the sample has no records; for those only
    the named flight's own timing is checked. Returns the number of disagreements."""
    def ts(col):
        return pd.to_datetime(col.astype(str).str.rstrip("Z").replace("", None))

    def read(t):
        return pd.read_csv(data_dir / table_file(t), keep_default_na=False)

    msgs = read("messages").merge(read("contacts")[["contact_id", "started_at"]], on="contact_id")
    sent_all = ts(msgs.started_at)
    fl = read("flights")
    fl["dep"], fl["landed"] = ts(fl.sched_dep_utc), ts(fl.actual_arr_utc)
    flight = fl.set_index("flight_id")
    seg = read("booking_segments").merge(fl, on="flight_id").sort_values(["pnr", "segment_no"])
    segs_of = {p: g for p, g in seg.groupby("pnr")}
    rp = read("reprotections")
    rp["at"] = ts(rp.offered_at)
    offers_of = {p: g for p, g in rp.groupby("pnr")}
    rf = read("refunds")
    rf["at"] = ts(rf.decided_at)
    refunds_of = {p: g["at"] for p, g in rf[rf.decision == "approved"].groupby("pnr")}
    br = read("bag_reports")
    br["done"] = ts(br.delivered_at)
    bags_of = {p: g for p, g in br.groupby("pnr")}
    rules = [(name, re.compile(rx)) for name, rx in STATES]
    counted, wrong = {}, {}
    for text, sent in zip(msgs.text, sent_all):
        rule = next((name for name, rx in rules if rx.search(text)), None)
        if rule is None:
            continue
        pnr = next((t for t in re.findall(r"\b[A-Z0-9]{6}\b", text) if t in segs_of), None)
        num = re.search(r"Nexa Air (\d+)", text)
        counted[rule] = counted.get(rule, 0) + 1
        ok = True
        if pnr is None:                   # outside the sample: "two days later" must still be ahead of the message
            if rule == "two days":
                m = FLIGHT_DATE.search(text)
                ok = bool(m) and (_printed(m[2], sent) - sent.date()).days >= -1
        elif rule in ("two days", "money back", "rebooked", "declined"):
            segs, offers = segs_of[pnr], offers_of.get(pnr, rp.iloc[0:0])
            if rule in ("two days", "money back"):
                cx = segs[(segs.status == "canceled") & (segs.flight_number == int(num[1]))]
                offers = offers[offers.original_flight_id.isin(cx.flight_id)]
            if rule == "money back":
                ok = len(offers) > 0 and not offers.accepted.isin([True, "true"]).any()
            else:
                made = offers[(offers.offered_flight_id != "") & (offers["at"] <= sent)]
                new = [flight.loc[int(x)] for x in made.offered_flight_id]
                ahead = [n.dep > sent for n in new]
                taken = made.accepted.isin([True, "true"]).tolist()
                if rule == "two days":
                    old = [flight.loc[int(x)].flight_date for x in made.original_flight_id]
                    ok = any(a and (date.fromisoformat(n.flight_date) - date.fromisoformat(o)).days == 2
                             for a, n, o in zip(ahead, new, old))
                elif rule == "rebooked":
                    ok = any(a and t for a, t in zip(ahead, taken))
                else:
                    ok = any(not t for t in taken)
        elif rule == "refunded":
            ok = bool((refunds_of.get(pnr, pd.Series(dtype="datetime64[ns]")) <= sent).any())
        elif rule == "tomorrow":
            segs = segs_of[pnr]
            nxt = (sent.normalize() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            ok = bool(((segs.flight_date == nxt) & (segs.dep > sent)).any())
        elif rule in ("cared", "return"):
            segs = segs_of[pnr]
            later = segs.segment_no.to_numpy()[:, None] < segs.segment_no.to_numpy()[None, :]
            ahead = (segs.dep > sent).to_numpy()
            if rule == "return":
                ok = bool(((segs.segment_no > 1) & (segs.dep > sent)).any())
            else:
                flown = (segs.landed <= sent).to_numpy()
                if "today" in text:
                    flown &= (segs.landed > sent - pd.Timedelta(hours=24)).to_numpy()
                ok = bool((later[flown] & ahead[None, :]).any())
        else:
            bags = bags_of.get(pnr)          # bag reports are a 2% sample: only a report that exists can disagree
            if bags is not None:
                ok = bool(((bags.kind == "delayed") & ~(bags.done <= sent)).any() if rule == "bag missing"
                          else (bags.done <= sent).any())
        wrong[rule] = wrong.get(rule, 0) + (not ok)
    print(f"\n{'what a message states about its booking':<62}{'count':>10}  status")
    for name, _ in STATES:
        bad = wrong.get(name, 0)
        print(f"{LABEL[name]:<62}{counted.get(name, 0):>10,}  {'OK' if not bad else f'{bad:,} disagree'}")
    return sum(wrong.values())


if __name__ == "__main__":
    main()
