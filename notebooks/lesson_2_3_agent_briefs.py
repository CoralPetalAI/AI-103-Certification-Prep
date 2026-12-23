"""Lesson 2.3: read Nexa Air's four agent briefs, and choose retrieval, memory, tools and knowledge for each agent.

Run it from the root of your fork, after `python generate_data.py`:

    python notebooks/lesson_2_3_agent_briefs.py

It prints each brief's tools and memory line (from the documents themselves), our choices for each agent, and two
checks on the data behind the retrieval choice: how many traveler messages carry an exact identifier (a Nexa Air
flight number) that keyword search finds and vector search can blur, and what file types the policy library holds
(an indexer has to crack each one). Change a choice, run it again.

Lab 2.3 in Resources/ walks you through it.
"""
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

DOCS = Path("Datasets/documents")
BRIEFS = {"disruption": "agent-brief-disruption.md", "baggage": "agent-brief-baggage.md",
          "policy": "agent-brief-policy.md", "status": "agent-brief-status.md"}

# Our choices (D1.1.3 retrieval and indexing; D1.1.4 memory, tools and knowledge).
CHOICES = {
    "disruption": {"retrieval": "hybrid + semantic ranker",
                   "memory": "conversation only (short-term)",
                   "tools": "OpenAPI tools for flights and bookings, behind a toolbox (MCP endpoint)",
                   "knowledge": "Foundry IQ knowledge base: the policy library"},
    "baggage": {"retrieval": "none: it reads what the traveler sends",
                "memory": "conversation only (short-term)",
                "tools": "Content Understanding and Speech as tools; a function for the draft-claim store",
                "knowledge": "none"},
    "policy": {"retrieval": "hybrid + semantic ranker, with citations",
               "memory": "none",
               "tools": "the knowledge base as its one search tool; a function for the rules engine",
               "knowledge": "Foundry IQ knowledge base: the policy library"},
    "status": {"retrieval": "none: status comes from the flight status API",
               "memory": "none",
               "tools": "a read-only OpenAPI tool for flight status; Translator",
               "knowledge": "none"},
}

FLIGHT = r"Nexa Air [0-9]+"


def read_brief(path):
    text = path.read_text(encoding="utf-8")
    field = lambda name: (re.search(rf"{name}: (.+?)(?= [A-Z][a-z]+: |$)", text, re.S) or [None, ""])[1].strip()  # noqa: E731
    tools = [t.strip().rstrip(".") for t in re.split(r",\s*(?:and\s+)?", field("Tools")) if t.strip()]
    return {"from": re.search(r"\*From: (.+?) ·", text)[1], "tools": tools, "memory": field("Memory") or "not stated"}


def briefs():
    return {k: read_brief(DOCS / "engagement" / f) for k, f in BRIEFS.items()}


def identifier_share(con):
    total, with_flight = con.sql(f"""
        SELECT COUNT(*), COUNT(*) FILTER (WHERE regexp_matches(text, '{FLIGHT}')) FROM messages""").fetchone()
    return total, with_flight


def policy_types():
    files = [p for p in (DOCS / "policy").rglob("*") if p.is_file()]
    return Counter(p.suffix.lstrip(".") for p in files)


def main():
    for k, b in briefs().items():
        c = CHOICES[k]
        print(f"\n{k} agent ({b['from']}): {len(b['tools'])} tools: {'; '.join(b['tools'])}")
        print(f"  memory in the brief: {b['memory']}")
        for part in ("retrieval", "memory", "tools", "knowledge"):
            print(f"  {part:<10} {c[part]}")
    total, flights = identifier_share(connect())
    print(f"\nMessages with a Nexa Air flight number: {flights} of {total} ({flights / total:.1%})")
    print("Policy library file types:", dict(policy_types()))


if __name__ == "__main__":
    main()
