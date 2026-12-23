"""Lesson 2.1: match Nexa Air's twelve AI requests to Microsoft Foundry services, then check the models in your Foundry.

Run it from the root of your fork, after `python generate_data.py`. The twelve requests, and the service for each:

    python notebooks/lesson_2_1_service_map.py

Can your Foundry deploy the models we chose?

    python notebooks/lesson_2_1_service_map.py --models --name <your Foundry resource>

Lab 2.1 in Resources/ walks you through it. The --models step only reads: `az cognitiveservices account list-models`
lists what the resource can deploy, and costs nothing. Sign in first with `az login` (Lesson 1.4).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

CATALOG = Path("Datasets/documents/engagement/request-catalog.md")

# Our choice for each request: (job, service family, the specific service or model). The jobs are the five of the
# exam objective (D1.1.2: generation, grounding, vector search, agent workflow, multimodal processing) plus language.
# Change a row, run it again.
CHOICES = {
    1: ("agent workflow", "Foundry Agent Service", "an agent with tools, on gpt-5.4-mini"),
    2: ("generation", "Foundry Models", "gpt-5.4-mini"),
    3: ("grounding", "Foundry IQ", "a knowledge base over the policy library"),
    4: ("multimodal processing", "Foundry Tools", "Azure Content Understanding"),
    5: ("multimodal processing", "Foundry Tools", "Azure Speech, then gpt-5.4-mini"),
    6: ("language", "Foundry Tools", "Azure Translator"),
    7: ("generation", "Foundry Models", "gpt-image-2.6-flare"),
    8: ("multimodal processing", "Foundry Models", "gpt-5.4-mini (image in, text out)"),
    9: ("multimodal processing", "Foundry Tools", "Azure Content Understanding"),
    10: ("vector search", "Foundry IQ", "a hybrid index with text-embedding-3-small"),
    11: ("language", "Foundry Tools", "Azure Language"),
    12: ("generation", "Foundry Models", "gpt-5.4 (grounded in the rules)"),
}

# The models above, and what --models checks for each (capabilities as `list-models` reports them).
MODELS = {"gpt-5.4": "chatCompletion", "gpt-5.4-mini": "agentsV2", "gpt-image-2.6-flare": "imageGenerations",
          "text-embedding-3-small": "embeddings"}


def read_catalog(path=CATALOG):
    """The request table from the CTO's catalog: number, request, who asked."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|$", line)
        if m:
            rows.append({"n": int(m[1]), "request": m[2], "from": m[3]})
    return rows


def service_map(rows):
    out = []
    for r in rows:
        job, family, pick = CHOICES[r["n"]]
        out.append({**r, "job": job, "service": family, "pick": pick})
    return out


def check_models(group, name):
    """Read-only: which of our models can this Foundry resource deploy, and with which capability?"""
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, "cognitiveservices", "account", "list-models", "-g", group, "-n", name, "-o", "json"],
                         capture_output=True, text=True)
    if res.returncode:
        sys.exit(f"list-models failed:\n{res.stderr.strip()}")
    catalog = json.loads(res.stdout)
    result = {}
    for model, cap in MODELS.items():
        hits = [m for m in catalog if m.get("name") == model]
        caps = hits[0].get("capabilities", {}) if hits else {}
        result[model] = {"available": bool(hits), "capability": cap, "has_capability": caps.get(cap) == "true",
                         "version": hits[0].get("version") if hits else None}
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--models", action="store_true", help="check the chosen models in your Foundry resource")
    ap.add_argument("--group", default="rg-ai103-lab")
    ap.add_argument("--name", help="your Foundry resource's name")
    a = ap.parse_args()
    rows = service_map(read_catalog())
    print(f"{'#':>2}  {'Request':<62} {'Service':<22} Pick")
    for r in rows:
        print(f"{r['n']:>2}  {r['request'][:62]:<62} {r['service']:<22} {r['pick']}")
    print("\nBy service:", dict(Counter(r["service"] for r in rows).most_common()))
    print("By job:    ", dict(Counter(r["job"] for r in rows).most_common()))
    if a.models:
        if not a.name:
            sys.exit("Give --name, your Foundry resource's name (az cognitiveservices account list -g rg-ai103-lab).")
        for model, r in check_models(a.group, a.name).items():
            mark = "yes" if r["available"] and r["has_capability"] else "NO"
            print(f"{model:<24} deployable: {mark:<3}  {r['capability']}  version {r['version']}")


if __name__ == "__main__":
    main()
