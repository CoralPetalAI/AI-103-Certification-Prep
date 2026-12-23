"""Generate the Nexa Air dataset as CSV files.

Usage:

The course data (seed 1030):
    python generate_data.py

A smaller, faster dataset for a quick test:
    python generate_data.py --scale 0.2

Only the sample form and the media pack, data untouched:
    python generate_data.py --extras-only

The media pack from a zip you already have:
    python generate_data.py --media-zip PATH

The course data without the media pack:
    python generate_data.py --no-media

Writes one CSV per table to the Datasets folder (next to this script), plus manifest.json, draws the sample
form, then adds the media pack (87 MB, downloaded once) and checks every file in it.
Every student who runs this with the default seed and the pinned packages gets exactly the
same data. Check yours with:  python validate_data.py
"""
import argparse
import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent / "Nexa-Air-Data-Scripts"))

from nexa.db import DEFAULT_CSV_DIR  # noqa: E402
from nexa.engine import load_engine  # noqa: E402
from nexa.fingerprint import document_fingerprints, folder_fingerprints  # noqa: E402
from nexa.media import media_step  # noqa: E402
from nexa.output import TABLE_ORDER, table_file, write_csv_files  # noqa: E402
from nexa.samples import build_samples  # noqa: E402

DEFAULT_SEED = 1030


def main():
    parser = argparse.ArgumentParser(description="Generate the Nexa Air dataset as CSV files.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED,
                        help="random seed; always use the default for course work (default: %(default)s)")
    parser.add_argument("--scale", type=float, default=1.0,
                        help="dataset size multiplier; 1.0 = the course size (default: %(default)s)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_CSV_DIR,
                        help="output folder (default: Datasets in the repository root)")
    parser.add_argument("--no-media", action="store_true",
                        help="skip the media pack (photos, clips and calls for Modules 7 to 9, 87 MB)")
    parser.add_argument("--media-zip", type=Path, metavar="PATH",
                        help="read the media pack from a zip you already downloaded")
    parser.add_argument("--extras-only", action="store_true",
                        help="only add the sample form and the media pack; the tables and documents stay untouched")
    args = parser.parse_args()
    if args.no_media and (args.media_zip or args.extras_only):
        parser.error("--no-media can't be combined with --media-zip or --extras-only")
    if args.extras_only:
        print(f"Sample form: {build_samples(args.out_dir)}")
        sys.exit(media_step(args.out_dir, args.media_zip))

    engine = load_engine()
    print(f"Generating Nexa Air data (seed={args.seed}, scale={args.scale})")
    tables, _ = engine.pipeline.generate(args.seed, args.scale)

    print(f"Writing CSV files to {args.out_dir}")
    write_csv_files(tables, args.out_dir)
    engine.pipeline.generate_documents(args.seed, tables, args.out_dir)
    manifest = dict(seed=args.seed, scale=args.scale, numpy=np.__version__, pandas=pd.__version__,
                    duckdb=duckdb.__version__, tables=folder_fingerprints(args.out_dir, TABLE_ORDER),
                    documents=document_fingerprints(args.out_dir))
    (args.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))

    print("\nTable row counts")
    for name in TABLE_ORDER:
        print(f"  {table_file(name):<28}{len(tables[name]):>12,}")
    print(f"\nManifest written to {args.out_dir / 'manifest.json'}")
    print(f"Sample form: {build_samples(args.out_dir)}")
    # The media pack comes last, so a media problem never costs the data.
    code = 0 if args.no_media else media_step(args.out_dir, args.media_zip)
    print("Next: python validate_data.py")
    sys.exit(code)


if __name__ == "__main__":
    main()
