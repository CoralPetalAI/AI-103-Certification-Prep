<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="assets/coral-petal-ai-academy-light.svg" width="420">
  </picture>
</p>

# AI-103: Developing AI Apps and Agents on Azure: Nexa Air

A **Petal Certification Prep** program from the Coral Petal AI Academy. You join Coral Petal AI as an Azure AI engineer on the Nexa Air engagement and build its AI apps and agents in Microsoft Foundry while you prepare for Microsoft's exam AI-103.

This repository is your lab workspace for the whole program. Start with the
[Setup Guide](Resources/Setup%20Guide.md). The files for later lessons arrive here before those lessons open.

## Course structure

[AI-103 - Developing AI Apps and Agents on Azure - Course Structure.pdf](AI-103%20-%20Developing%20AI%20Apps%20and%20Agents%20on%20Azure%20-%20Course%20Structure.pdf) lists every course, module and lesson, with the quizzes,
projects and final exam, in the order you take them.

## Quick start: the Nexa Air data

The [Setup Guide](Resources/Setup%20Guide.md) explains steps 1 and 2 (Lesson 1.4). Lesson 1.5 covers step 3. You need
Python 3.13.

1. Fork this repository to your own GitHub account and clone your fork.
2. Create a virtual environment and install the pinned packages.

   Mac and Linux:
   ```
   python3.13 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   Windows:
   ```
   py -3.13 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Generate the data, then check it:
   ```
   python generate_data.py
   python validate_data.py
   ```
   `validate_data.py` ends with "All files match": your data is byte for byte the same as everyone else's, so your
   answers can be compared with the lessons'.

## The data

`generate_data.py` builds Nexa Air's data into a `Datasets/` folder (one to two minutes on a laptop, about 165 MB):

| # | What | Files |
|---|---|---|
| 1 | Network and operations, 2025 and 2026 | `airports`, `routes`, `fleet`, `flights`, `disruption_events`, `crew_members`, `crew_duties` |
| 2 | Travelers and bookings (a 2% sample of November and December 2026 travel) | `travelers`, `bookings`, `booking_segments`, `seat_inventory`, `reprotections`, `refunds` |
| 3 | Passenger-rights decisions, 2025 and 2026 | `compensation_decisions` |
| 4 | Contact centers | `contact_volume_hourly`, `contacts` (a 1% sample), `messages` |
| 5 | Baggage | `bag_reports`, `bag_claims` |
| 6 | The 2026 policy search tool and three test sets | `policy_search_pilot`, `eval_policy_qa`, `eval_disruption_cases`, `search_relevance_labels` |
| 7 | Phase 1 records, March and May 2027 | `dryrun_traces.jsonl`, `pilot_calls`, `pilot_eval_scores`, `indexer_runs`, `approvals` |
| 8 | Documents | `documents/`: the policy library (help pages and PDFs), maintenance and ground-equipment documents, claim packs, engagement documents, a safety test set, service notices and the Azure estate export |
| 9 | A sample form | `samples/itemized-claim-sheet.pdf`: an itemized claim sheet with a table and checkboxes, for Lesson 9.5 (a sample, not a claim) |

As its last step the script adds the media pack for Modules 7 to 9: 199 photos, 6 masks for editing photos, 6 clips and
40 customer calls in `Datasets/media/`, one download of 87 MB from this repository's Releases page. If the pack can't be
downloaded yet, your tables and documents are still complete: run `python generate_data.py --extras-only` later.

Tables are CSV files (UTF-8, a header row) and one JSON Lines file of trace spans. Times ending in `Z` are UTC.
Money is in US dollars unless a column or document says otherwise.

## Reading the data

```python
import sys
sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect

con = connect()                              # one DuckDB view per file in Datasets/
con.sql("SELECT status, COUNT(*) FROM flights GROUP BY status").show()
```

## Never commit the data

`Datasets/` is generated, large and identical for everyone, so it stays out of Git: the `.gitignore` files make sure
of it. Commit your notebooks and code, never the data.

## Options

| # | Command | What it does |
|---|---|---|
| 1 | `python generate_data.py --scale 0.2` | Builds a smaller, faster sample for quick experiments |
| 2 | `python generate_data.py --out-dir somewhere` | Uses another output folder |
| 3 | `python generate_data.py --no-media` | Leaves out the media pack |
| 4 | `python generate_data.py --extras-only` | Adds only the sample form and the media pack. Your tables and documents stay as they are |
| 5 | `python generate_data.py --media-zip PATH` | Takes the media pack from a zip you already downloaded |

Lessons and quizzes always use the default size and seed.

## How reproducibility works

The generator is a fixed program with a fixed seed and pinned package versions, so it builds the same tables and
documents on Windows, macOS and Linux. `validate_data.py` compares a fingerprint of every file (images by their
pixels) with `Nexa-Air-Data-Scripts/reference_manifest.json`, and every media file with the list in
`Nexa-Air-Data-Scripts/media/`. The generator ships compiled: the patterns in the
data are for you to discover in the lessons.

## Repository layout

```
README.md                     this file
AI-103 - Developing AI Apps and Agents on Azure - Course Structure.pdf
                              every course, module and lesson, with the quizzes, projects and final exam
generate_data.py              builds the Nexa Air data into Datasets/ and adds the media pack
validate_data.py              checks your data matches everyone else's
requirements.txt              pinned packages
Resources/                    the setup guide, the study plan template, the lab guides, the project briefs, and the pages for
                             the exam (Module 12): pacing card, score tracker, lesson list, study plan, checklist (Markdown and PDF)
labs/lab_env.py               checks your tools, creates your budget and lab, and cleans up (Lesson 1.4)
notebooks/                    the lesson scripts, starting with the first look at the data (Lesson 1.5)
nexa_air_api/, nexa_air_mcp.py  Nexa Air's mock booking API and its MCP server, the tools of Module 5's agents (Lessons 5.1 and 5.3)
deploy/, .dockerignore        the same API and MCP server on your Azure Container Apps, in a resource group of their own (Lesson 5.3),
                             and the connection files of Labs 5.3 and 9.4
azure.yaml, infra/            Nexa Air's Foundry platform as code: the Azure Developer CLI project and its Bicep template (Lesson 3.3)
projects/                     the starters of the lab projects, one folder each: p1 is Project 1, the platform blueprint,
                              p2 is Project 2, the flight disruption agent, p3 is Project 3, the baggage claim intake
                              assistant, and p4 is Project 4, the readiness review
Nexa-Air-Data-Scripts/        the compiled data engine, the DuckDB helper, the reference fingerprints and the media file list
.github/workflows/            checks the data on Windows, macOS and Linux; foundry-cicd.yml deploys the platform from your fork (Lesson 3.3)
.gitignore                    keeps generated data out of GitHub
assets/                       logos for this README
```

## Getting help

Book a 1:1 session with a Coral Petal AI instructor, ask the Petal Agent on your student dashboard, or post in
the Slack community. Learn more at [coralpetal.ai](https://coralpetal.ai).

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft, and the
Microsoft Certification comes only from passing Microsoft's exam. Microsoft and Azure are trademarks of Microsoft Corporation.

---

© 2026 Coral Petal AI. All rights reserved.
