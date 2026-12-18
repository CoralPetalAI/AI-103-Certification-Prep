"""Verify that your Nexa Air CSV files are identical to everyone else's.

Usage:
    python validate_data.py                          # checks Datasets
    python validate_data.py --data-dir path/to/folder

Compares row counts and SHA-256 checksums of every data file, and the checksum of every document
(images by their pixels), against reference_manifest.json (published for the default seed and scale).
"""
import argparse
import json
import sys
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
    print("\nAll files match. Your data is identical to everyone else's.")


if __name__ == "__main__":
    main()
