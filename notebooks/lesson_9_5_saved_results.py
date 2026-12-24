"""Lab 9.5: put our saved results in place, so that you send Azure a sample and not all 540 files.

Nexa Air has 240 claim forms and 300 receipts. lesson_9_5_extract.py keeps what Azure returns for each file in .cu_cache/, and
never sends a file that has a result there. This script puts our own results into that folder, for every file outside your
sample. You send 30 forms and 40 receipts yourself, for less than a dollar. Run it from the root of your fork; Lab 9.5 in
Resources/ says when:

    python notebooks/lesson_9_5_saved_results.py fill      # before your first paid call: our results, put in place
    python notebooks/lesson_9_5_saved_results.py sample    # after forms and receipts: the counts of your own sample
    python notebooks/lesson_9_5_saved_results.py remove    # takes our results out again, to send every file yourself

fill never replaces a result of yours, and you can run it as often as you like. It calls no model and costs nothing.

Our results are in lesson_9_5_saved_results.json.gz, next to this script. They're from our run of December 21, 2026, as Azure
returned them, except for two things: we left out the ID of each request, and a content warning on two receipts that list
underwear. Of prebuilt-read, we kept only the text of each receipt. The names and account digits in them are made up, like all
data of Nexa Air. In .cu_cache/, each file of ours starts with "saved_by". Yours don't.
"""
import argparse
import gzip
import json
import os
import sys
from pathlib import Path

SAVED = Path(__file__).with_suffix(".json.gz")
CLAIMS = Path("Datasets/documents/claims")
CACHE = Path(os.environ.get("CU_CACHE", ".cu_cache"))      # the same folder as in lesson_9_5_extract.py

# ---- your sample: the first packs in order, and four more that add pounds, totals by hand and sums that don't add up
MORE = {"PK-039", "PK-053", "PK-136", "PK-239"}
FORM_PACKS = {f"PK-{n:03d}" for n in range(1, 27)} | MORE         # PK-001 to PK-026 and the four: 30 forms
RECEIPT_PACKS = {f"PK-{n:03d}" for n in range(1, 19)} | MORE      # every receipt of PK-001 to PK-018 and the four: 40

KINDS = (("Forms", "l95_claim_form", "form.*"), ("Receipts", "l95_receipt", "receipt-*.*"),
         ("OCR text", "prebuilt-read", "receipt-*.*"))       # what it is, its analyzer, its files in a pack


def is_ours(path):
    return path.read_text(encoding="utf-8").startswith('{"saved_by"')


def state():
    """One sentence per analyzer: how many results are ours, how many are yours, and how many files are left to send."""
    out = []
    for kind, analyzer, pattern in KINDS:
        files = [CACHE / analyzer / f"{p.parent.name}_{p.name}.json" for p in CLAIMS.glob(f"PK-*/{pattern}")]
        there = [is_ours(f) for f in files if f.exists()]
        out.append(f"{kind}: {sum(there)} ours, {len(there) - sum(there)} yours, {len(files) - len(there)} to send.")
    return " ".join(out)


def fill():
    """Each of our results into its place, unless there's one already."""
    saved = json.loads(gzip.decompress(SAVED.read_bytes()).decode("utf-8"))
    new = 0
    for analyzer, results in saved["results"].items():
        (CACHE / analyzer).mkdir(parents=True, exist_ok=True)
        for name, result in results.items():
            place = CACHE / analyzer / f"{name}.json"
            if not place.exists():
                part = place.with_suffix(".part")                   # whole or not at all, even if you stop it halfway
                part.write_text(json.dumps({"saved_by": saved["saved_by"], **result}), encoding="utf-8")
                part.replace(place)
                new += 1
    print(f"{new} of our results put in place. {state()}")


def remove():
    """Takes out what fill put in. Your own results stay."""
    ours = [f for _, analyzer, _ in KINDS for f in (CACHE / analyzer).glob("*.json") if is_ours(f)]
    for f in ours:
        f.unlink()
    print(f"{len(ours)} of our results taken out. {state()}")


def sample():
    """The counts of forms_run.json and receipts_run.json, for the files of your sample only."""
    forms, receipts = Path("forms_run.json"), Path("receipts_run.json")
    if forms.exists():
        run = json.loads(forms.read_text(encoding="utf-8"))
        mine = [f for f in run["forms"] if f["pack"] in FORM_PACKS]
        person = sum(r["pack"] in FORM_PACKS for r in run["review"])
        wrong = [f"{f['pack']} {k}" for f in mine for k, v in f["fields"].items() if not v["right"]]
        print(f"Your {len(mine)} forms: {person} of {sum(len(f['fields']) for f in mine)} fields for a person, "
              f"{len(wrong)} wrong", wrong or "")
    if receipts.exists():
        mine = [r for r in json.loads(receipts.read_text(encoding="utf-8"))["receipts"]
                if r["id"].split("/")[0] in RECEIPT_PACKS]
        paid = sum(not r["to_person"] for r in mine)
        print(f"Your {len(mine)} receipts: {paid} pass every check, {len(mine) - paid} for a person")
    if not forms.exists() and not receipts.exists():
        print("No forms_run.json and no receipts_run.json here yet. Lab 9.5 writes them in sections 4 and 5.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["fill", "sample", "remove"])
    a = ap.parse_args()
    if not CLAIMS.is_dir():
        sys.exit(f"{CLAIMS} isn't here. Run this from the root of your fork, after python generate_data.py.")
    {"fill": fill, "sample": sample, "remove": remove}[a.step]()
