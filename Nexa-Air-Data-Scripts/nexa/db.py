"""Load the Nexa Air CSV files into DuckDB so they can be queried with SQL.

    from nexa.db import connect
    con = connect()                       # default: Datasets/ in the repository root (works from any subfolder)
    con.sql("SELECT COUNT(*) FROM flights").show()
"""
from pathlib import Path

import duckdb

DEFAULT_CSV_DIR = Path(__file__).resolve().parents[2] / "Datasets"


def connect(csv_dir=DEFAULT_CSV_DIR, database=":memory:", materialize=False):
    """Return a DuckDB connection with one view per CSV file (view name = file name), in UTC.

    materialize=True loads each CSV into a table instead: slower to open, much faster for many queries.
    """
    csv_dir = Path(csv_dir)
    files = sorted(csv_dir.glob("*.csv")) + sorted(csv_dir.glob("*.jsonl"))
    if not files:
        raise FileNotFoundError(f"No CSV files in {csv_dir}. Run: python generate_data.py")
    con = duckdb.connect(database)
    con.execute("SET TimeZone='UTC'")  # every date and hour in the data is UTC: same numbers on every laptop
    kind = "TABLE" if materialize else "VIEW"
    for f in files:
        path = f.as_posix().replace("'", "''")
        reader = (f"read_json('{path}', format='newline_delimited', sample_size=-1)" if f.suffix == ".jsonl"
                  else f"read_csv('{path}', header=true, sample_size=-1)")
        con.execute(f"CREATE OR REPLACE {kind} {f.stem} AS SELECT * FROM {reader}")
    return con
