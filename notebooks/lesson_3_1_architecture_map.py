"""Lesson 3.1: turn the Chief Technology Officer's architecture requirements into Nexa Air's Foundry design, and draw it.

Run it from the root of your fork, after `python generate_data.py`:

    python notebooks/lesson_3_1_architecture_map.py                    # each requirement and what answers it
    python notebooks/lesson_3_1_architecture_map.py --zones            # 2026 chat and app contacts by data zone
    python notebooks/lesson_3_1_architecture_map.py --regions eastus2 swedencentral uksouth
                                                                       # which deployment types each region offers
    python notebooks/lesson_3_1_architecture_map.py --quota eastus2 swedencentral
                                                                       # your subscription's quota for the model
    python notebooks/lesson_3_1_architecture_map.py --diagram architecture.md
                                                                       # the design as a Mermaid diagram

Lab 3.1 in Resources/ walks you through it.
--regions and --quota only read: `az cognitiveservices model list` and `az cognitiveservices usage list` cost nothing
and change nothing. Sign in first with `az login` (Lesson 1.4). A .md file holds the diagram in a Markdown ```mermaid
block, which GitHub and the Markdown preview of VS Code draw; any other file name gets the Mermaid text alone.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")

REQUIREMENTS = Path("Datasets/documents/engagement/architecture-requirements.md")
MODEL = "gpt-5.4-mini"  # the workhorse model you chose in Lesson 2.2

# Which data zone serves each contact center's travelers (core facts: the UK Center in Manchester serves UK and EU
# travelers; the two US centers serve US travelers). UK and EU travelers' data stays in Europe (requirement 1).
ZONE_OF_CENTER = {"US Center Central": "US", "US Center East": "US", "UK Center": "EU"}

# Our design: the parts that answer each requirement (requirement number -> parts). Change a row, run it again.
DESIGN = {
    1: ["Foundry resource US (East US 2), Data Zone US deployments",
        "Foundry resource EU (Sweden Central), Data Zone EU deployments"],
    2: ["Subscriptions: development, test, production", "One Microsoft Entra ID tenant"],
    3: ["Keys switched off; managed identities and Azure roles"],
    4: ["Private endpoints for Foundry, search, storage and Cosmos DB",
        "Agent subnet delegated to Microsoft.App/environments"],
    5: ["One Microsoft Entra agent identity per agent"],
    6: ["Application Insights and Log Analytics in each data zone, connected to its projects"],
    7: ["Bicep and the Azure Developer CLI, run by a pipeline (Lesson 3.3)"],
    8: ["Deployment sizes and monthly cost (Lesson 3.2, Project 1)"],
}

# The Foundry resources the diagram draws: a short name of its own, the environment (which is a subscription), the data
# zone and the region. Add a row, draw it again.
RESOURCES = [
    ("US", "Production", "US", "East US 2"),
    ("EU", "Production", "EU", "Sweden Central"),
]

# Inside each Foundry resource: one project per agent, so files, conversations and indexes stay apart, and the
# standard agent setup's own data resources (you own them: customer-managed keys, private endpoints).
PROJECTS = ["disruption agent", "baggage intake", "policy assistant", "status updates"]
AGENT_DATA = ["Azure Storage (files)", "Foundry IQ search (vector stores)", "Azure Cosmos DB (conversations)"]


def read_requirements(path=REQUIREMENTS):
    """The numbered requirements from the CTO's document: [(number, text)]."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"(\d+)\.\s+(.+)$", line.strip()):
            rows.append((int(m[1]), m[2]))
    return rows


def design(rows):
    """Each requirement with the parts that answer it; fails if a requirement has no answer."""
    missing = [n for n, _ in rows if n not in DESIGN]
    if missing:
        raise SystemExit(f"No design yet for requirement(s) {missing}: add them to DESIGN.")
    return [{"n": n, "requirement": text, "parts": DESIGN[n]} for n, text in rows]


def zone_contacts(con):
    """2026 web chat and app messaging contacts offered, by the data zone that serves them."""
    rows = con.sql("""
        SELECT center, SUM(offered) AS contacts
        FROM contact_volume_hourly
        WHERE year(hour_utc) = 2026 AND channel IN ('web chat', 'app messaging')
        GROUP BY center""").fetchall()
    zones = {}
    for center, n in rows:
        zones[ZONE_OF_CENTER[center]] = zones.get(ZONE_OF_CENTER[center], 0) + int(n)
    return zones


def _az(*args):
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, *args, "-o", "json"], capture_output=True, text=True)
    if res.returncode:
        sys.exit(f"az {' '.join(args[:3])} failed:\n{res.stderr.strip()}")
    return json.loads(res.stdout)


def region_skus(regions, model=MODEL):
    """Read only: the deployment types (SKU names) each region offers for the model."""
    out = {}
    for loc in regions:
        skus = set()
        for m in _az("cognitiveservices", "model", "list", "-l", loc):
            if m.get("model", {}).get("name") == model:
                skus |= {s["name"] for s in m["model"].get("skus", [])}
        out[loc] = sorted(skus)
    return out


def quota(regions, model=MODEL):
    """Read only: your subscription's quota for the model, per deployment type (units in use, limit)."""
    out = {}
    for loc in regions:
        for u in _az("cognitiveservices", "usage", "list", "-l", loc):
            name = u["name"]["value"]
            if name.endswith("." + model):
                out[f"{loc} {name.split('.')[1]}"] = [u["currentValue"], u["limit"]]
        if not any(k.startswith(loc + " ") for k in out):
            print(f"{loc}: Azure lists no quota for {model} here")
    return out


def mermaid(rows):
    """The design as a Mermaid flowchart: the Foundry resources, their projects, and the parts around them."""
    lines = ["flowchart LR", '  tenant["One Microsoft Entra ID tenant"]',
             '  pipeline["Pipeline: Bicep + Azure Developer CLI"]']
    # one place to monitor per data zone, because traces can hold a traveler's words (requirement 1)
    monitors = {zone: f"monitor{i}" for i, zone in enumerate(dict.fromkeys(r[2] for r in RESOURCES))}
    lines += [f'  {node}["Data zone {zone}: Application Insights + Log Analytics"]' for zone, node in monitors.items()]
    for name, environment, zone, region in RESOURCES:
        lines.append(f'  subgraph {name}["{environment} subscription: Foundry {zone}, {region}"]')
        lines.append(f'    {name}_dep["Data Zone {zone} deployments: {MODEL}"]')
        for i, p in enumerate(PROJECTS):
            lines.append(f'    {name}_p{i}["Project: {p}"]')
            lines.append(f"    {name}_dep --> {name}_p{i}")
        for i, d in enumerate(AGENT_DATA):
            lines.append(f'    {name}_d{i}["{d}"]')
        lines.append(f'    {name}_pe["Private endpoints + agent subnet"]')
        lines.append("  end")
        lines += [f"  tenant --> {name}", f"  pipeline --> {name}", f"  {name} --> {monitors[zone]}"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--zones", action="store_true", help="2026 chat and app contacts by data zone")
    ap.add_argument("--regions", nargs="+", help="Azure regions to check (read only)")
    ap.add_argument("--quota", nargs="+", help="Azure regions whose quota to read (read only)")
    ap.add_argument("--diagram", type=Path, help="write the Mermaid diagram to this file")
    a = ap.parse_args()
    rows = design(read_requirements())
    for r in rows:
        print(f"{r['n']}. {r['requirement']}")
        for p in r["parts"]:
            print(f"     -> {p}")
    parts = {p for r in rows for p in r["parts"]}
    print(f"\n{len(rows)} requirements, {len(parts)} design parts; {len(PROJECTS)} projects in each Foundry resource")
    if a.zones:
        from nexa.db import connect
        z = zone_contacts(connect())
        total = sum(z.values())
        for k, n in sorted(z.items(), key=lambda kv: -kv[1]):
            print(f"Data zone {k}: {n:>10,} chat and app contacts in 2026  ({n / total:.1%})")
    if a.regions:
        for loc, skus in region_skus(a.regions).items():
            print(f"{loc:<16} {MODEL}: {', '.join(skus) or 'not offered'}")
    if a.quota:
        for k, (used, limit) in quota(a.quota).items():
            print(f"{k:<40} {used:>6.0f} of {limit:,.0f} units in use")
    if a.diagram:
        text = mermaid(rows)
        if a.diagram.suffix == ".md":
            text = f"```mermaid\n{text}```\n"
        a.diagram.write_text(text, encoding="utf-8")
        print(f"wrote {a.diagram}")


if __name__ == "__main__":
    main()
