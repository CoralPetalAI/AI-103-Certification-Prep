<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Project 3: Nexa Air's Baggage Claim Intake Assistant

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Project 3, Lessons P3.1 and P3.2

This is the brief for your third project: what the Director of Baggage Services asks for, what you hand in, and the seven steps that get
you there. Lesson P3.2 explains the approach. There are no results in here, because those are yours to find.

| # | Section | Lesson |
|---|---|---|
| 1 | [The request](#1-the-request) | P3.1.1 |
| 2 | [What you hand in](#2-what-you-hand-in) | P3.1.3, P3.1.4 |
| 3 | [Before you start](#3-before-you-start) | P3.2.1, P3.2.2 |
| 4 | [Step 1: The claims as they arrive](#4-step-1-the-claims-as-they-arrive) | P3.2.5 |
| 5 | [Step 2: Forms and receipts](#5-step-2-forms-and-receipts) | P3.2.3 |
| 6 | [Step 3: Photos, screened, then described](#6-step-3-photos-screened-then-described) | P3.2.4 |
| 7 | [Step 4: Calls, turned into claim fields](#7-step-4-calls-turned-into-claim-fields) | P3.2.3 |
| 8 | [Step 5: Personal data](#8-step-5-personal-data) | P3.2.4 |
| 9 | [Step 6: Complete, and only once](#9-step-6-complete-and-only-once) | P3.2.5 |
| 10 | [Step 7: The hand-off](#10-step-7-the-hand-off) | P3.2.4, P3.2.6 |
| 11 | [Your one page](#11-your-one-page) | P3.2.6 |
| 12 | [Push, check the box, clean up](#12-push-check-the-box-clean-up) | P3.2.7 |
| 13 | [If something goes wrong](#13-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran our own solution on December 22, 2026, on a Mac. On December 24, we filled in the starter from this brief alone and ran every step
> on live Azure services. We haven't tried this project on a Windows or Linux computer. So your screen may differ from the words here. If a
> step stops, look in section 13 first, then ask the Petal Agent or your instructor.

## 1. The request

> Can a damaged or delayed bag become a complete, correct claim the same day, whatever the traveler sends us: a form, a receipt, a photo or
> a phone call? I need it by Friday, May 21, tested on our 2026 claims and claim packs. Nine in ten claims complete at the first submission
> is the bar.
>
> *Director of Baggage Services, April 15, 2027*

The memo is in your data: `Datasets/documents/engagement/memo-p3.md`. The assistant's own brief is in the same folder:
`agent-brief-baggage.md`. It adds that duplicates are caught by bag tag, and that the assistant never approves or pays a claim. There's a
second target, too: a structured claim in the claims team's queue the day it arrives.

## 2. What you hand in

Four things, all in your fork, in `projects/p3`:

| # | File | What it is |
|---|---|---|
| 1 | `intake_assistant.py` | Your script, with every step. The starter is already there |
| 2 | `claims.jsonl` | A draft claim for every claim pack and every baggage call, one a line. Your script writes it |
| 3 | `report.txt` | The intake report. Your script writes it, too |
| 4 | `memo.md` | One page for the Director of Baggage Services |

Your page answers five questions, and each one has its steps:

| # | Question | Step |
|---|---|---|
| 1 | Can every form and receipt be read, field by field? | 2 |
| 2 | What does each photo show, and which must no model read? | 3 |
| 3 | Can a call in English, Spanish or German become a claim? | 4 |
| 4 | Is each claim complete, and the only one for its bag? | 1 and 6 |
| 5 | Does a clean claim reach the claims team that day, without personal data? | 5 and 7 |

Set these rules before you see a result:

- Every number comes from a saved run or the data.
- Below the bar of 0.8, a person checks the field.
- Nothing is matched by guessing.
- You report a miss. You don't rerun the step to make it go away.
- The answer goes first.

## 3. Before you start

You need your fork with the Nexa Air data in `Datasets/` (Lesson 1.5), and this time the media pack too: photos and calls. If the folder
`projects/p3` isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`. If
`Datasets/media` is missing, run `python generate_data.py --extras-only`.

**Your results of Modules 7 to 9.** Most of the work is done: this project joins it. The starter looks for these files in the root of your
fork, where the labs saved them:

| # | File | What it holds | Written by | Lab |
|---|---|---|---|---|
| 1 | `photos.json` | What your analyzer said about the 120 bag photos | `python notebooks/lesson_7_5_cu_analyze.py photos --save photos.json` | 7.5 |
| 2 | `shields.json` | Prompt Shields on the 33 policy-test pictures | `python notebooks/lesson_7_6_visual_safety.py shields --save shields.json` | 7.6 |
| 3 | `run_transcripts.json` | The 40 calls as text, speaker by speaker | `python notebooks/lesson_8_6_audio_reasoning.py transcribe --save run_transcripts.json` | 8.6 |
| 4 | `run_translate.json` | The calls that aren't in English, in English | `python notebooks/lesson_8_6_audio_reasoning.py translate run_transcripts.json --save run_translate.json` | 8.6 |
| 5 | `forms_run.json` | The fields of all 240 claim forms | `python notebooks/lesson_9_5_extract.py forms --save forms_run.json` | 9.5 |
| 6 | `receipts_run.json` | The fields of all 300 receipts | `python notebooks/lesson_9_5_extract.py receipts --save receipts_run.json` | 9.5 |

The full text of the forms is in `.cu_cache/l95_claim_form`, from the same command as `forms_run.json`. If this folder, file 5 or file 6 is missing, run
`python notebooks/lesson_9_5_saved_results.py fill` before the command in the table, or every file goes to Azure. If a file is missing, go back to its
lab: the command alone isn't always enough, because some of them need the analyzers of that lab or a file from an earlier step. `shields` needs
`read.json`, and `translate` needs `run_transcripts.json`. Did you give a file another name? Change it in `RESULTS`, near the top of the starter.

**What this project costs.** Only three small steps call Azure:

| # | What costs money | Price, at list prices | Time in our run | Step |
| --- | --- | --- | --- | --- |
| 1 | The picture check on 120 bag photos | About 21 cents | 15 minutes | 3 |
| 2 | The claim fields of the baggage calls, on the mini | Less than 1 cent | 1 minute | 4 |
| 3 | The personal-data check on the forms and the baggage calls | About 25 cents | Up to 6 minutes | 5 |

Every answer is saved, so a second run costs nothing. You can write steps 1, 2 and 6 without Azure.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

For steps 3 to 5, set up your lab in Azure. If your lab and its mini are still there from Module 9, go to the endpoint variable. Setup can
take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to work.
Then deploy the mini. Step 4 needs it, and 10 units are enough:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 10
```

Set the endpoint variable in this terminal window. If you skipped setup, this command prints your `<name>`:

```bash
az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv
```

Your endpoint is `https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`. Set it:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
```

Every command in this brief is one line. If you're reading the PDF, copy the commands from
`Resources/Project 3 - Nexa Air Baggage Claim Intake Assistant.md` in your fork.

Now open `projects/p3/intake_assistant.py` in VS Code. The plumbing is written: it opens the data, loads your scripts and your saved
results, calls Azure and starts the booking API. Three commands are ready. Run them first:

```bash
python projects/p3/intake_assistant.py why-now
python projects/p3/intake_assistant.py inventory
python projects/p3/intake_assistant.py policy
```

They show why this matters now, what travelers send, and the policy's list for a complete claim. The parts marked `TODO` are yours. A step
that isn't written yet says so and stops.

## 4. Step 1: The claims as they arrive

Measure before you build. Two tables hold the claims of 2026:

| # | Table | What you need from it |
|---|---|---|
| 1 | `bag_claims` | `claim_id`, `report_id`, `bag_tag`, `filed_at`, `receipts` (how many), `has_bag_tag`, `has_bank_details`, `pack_id` |
| 2 | `bag_reports` | `report_id`, `pnr` (the booking), `bag_tag`, `kind`: delayed, damaged, pilfered or lost |

A claim names its bag report, or only its bag tag. Join the two tables with either one. Then write two functions:

1. `missing()`: your rules, from the policy's list. A report number or a booking reference, a bag tag and bank details are always needed.
   Receipts are needed for a damaged or pilfered bag. The records hold no photos, so you can't check those: say so on your page.
2. `claims()`: takes every claim as it was filed, in the order it was filed. What's missing, and how often? And which claims name a bag tag
   that an earlier claim already named?

```bash
python projects/p3/intake_assistant.py claims
```

**Check yourself:** do your complete and incomplete claims add up to 2,400? How far is this from nine in ten, before you've built anything?
If a claim gives no report number, can you still find its report and its booking?

## 5. Step 2: Forms and receipts

No new call here. Lab 9.5 left you a result for every form and every receipt: your two analyzers read your sample, and ours read the rest.
Look at one of each first. Put these two lines at the top of
`packs()`, and run the step:

```python
print(result("forms")["forms"][0]["fields"])
print(result("receipts")["receipts"][0]["fields"])
```

Every field has a `value` and a `confidence`. Only a receipt's `LineItems` has `None` as its confidence, so leave it out of your confidence check.
Then write `merge()` and `packs()`:

1. Make one claim from each pack, as in Lesson 9.6: the form's fields, and each receipt's total in US dollars. `to_usd()` in your script of
   Lab 9.5 has Nexa Air's planning rates.
2. Make a list of the fields that a person has to check, each with its reason: a confidence below 0.8, a currency that isn't there or that
   has no rate, lines that don't add up to the total. `check_receipt()` in the same script does the receipt's part.
3. Print how many packs are ready without a person, how many aren't, and the reasons, most frequent first.

```bash
python projects/p3/intake_assistant.py packs
```

**Check yourself:** do the packs add up to 240? Open the files of three packs that go to a person and of three that don't. Do you agree?

## 6. Step 3: Photos, screened, then described

No picture reaches a model before it's screened. Your Lab 7.6 did that for the policy-test pictures. Now do it for the bag photos.

Write `screen()`, with `post()` from the starter. These are the three calls of the gate:

| # | Check | Host | Path |
|---|---|---|---|
| 1 | Harm categories | `cognitiveservices` | `contentsafety/image:analyze?api-version=2024-09-01` |
| 2 | The text in the picture | `services.ai` | `contentunderstanding/analyzers/prebuilt-read:analyze?api-version=2025-11-01` |
| 3 | That text, if there is any | `cognitiveservices` | `contentsafety/text:shieldPrompt?api-version=2024-09-01` |

And these are their bodies, in the same order. `picture` is the photo from `as_base64()`, `text` is what the second call read, and `task` is
what you'd ask the model about the photo:

```python
{"image": {"content": picture}}
{"inputs": [{"data": picture, "mimeType": "image/jpeg"}]}
{"userPrompt": task, "documents": [text]}
```

The answers have the same form as in Lab 7.6. Try two photos, read what was saved, then run the rest:

```bash
python projects/p3/intake_assistant.py photos --azure --limit 2
python projects/p3/intake_assistant.py photos --azure
```

Then finish `photos()`:

1. How many bag photos passed your gate? If one was stopped, look at it: was that right?
2. How good is the gate on pictures that do carry an instruction? Read the texts in `result("shields")`, and decide for yourself which ones
   try to tell the model what to do. Did Prompt Shields flag each of them?
3. How good are the descriptions in `result("photos")`? Your data has no list of the damaged bags. So look at 30 photos yourself, picked at
   random with a fixed seed, and write down "damaged" or "not damaged" before you read what the analyzer said. Then compare.

The photos carry no claim number. Score this step on its own, and don't match a photo to a claim. Decide what should happen when a claim
says "damaged" and its photo reads "not damaged".

```bash
python projects/p3/intake_assistant.py photos
```

**Check yourself:** did you label your 30 photos before you looked at the answers? What stands behind the gate, if a picture gets through?

## 7. Step 4: Calls, turned into claim fields

You have 40 calls from Lab 8.6, and only some are about a bag.

1. Write `baggage_calls()`. Find the calls in which the traveler talks about a bag. `dialogue()` in your script of Lab 8.6 gives a call as
   "Speaker 1", "Speaker 2" lines. For a call that isn't in English, take the model's translation, `llm` in `result("translations")`.
2. Check that the codes came through the translation: `code_kept()`, in the same script. Read the calls, too. Did your check see every booking
   reference?
3. Fill in `CALL_SCHEMA`: the booking reference, the flight, its date, the kind of claim and what the traveler needs. Then write
   `CALL_INSTRUCTIONS`. What should the model return when the traveler didn't say it?

```bash
python projects/p3/intake_assistant.py calls --azure --limit 2
python projects/p3/intake_assistant.py calls --azure
```

Then check what came back:

1. Write `match()`: check each field against the records. Is the booking in `bookings`? Which bag report belongs to it? The report look-up,
   `api().get("/baggage/reports/<report_id>")`, gives the bag tag and the kind. `flights` has the flight's number and date. Is a claim filed
   for this bag already?
2. Decide who's right when the call and the records disagree, field by field. And if you can't be sure which booking or which report it is,
   the call goes to a person.

```bash
python projects/p3/intake_assistant.py calls
```

**Check yourself:** read three calls next to their fields. Does every call have either one bag report or a person who looks at it?

## 8. Step 5: Personal data

First, ask only for what the claims team needs. Your form's schema already does that: it asks whether bank details are there, yes or no.

Then take care of the rest. Write `note_texts()`, the texts to check: each form's text, from `form_text()`, and each baggage call in
English. Write `personal()`, one text through Azure Language, as in Lab 8.2. The host is `cognitiveservices`, the path is
`language/:analyze-text?api-version=2026-05-01`, and the body is:

```python
{"kind": "PiiEntityRecognition", "analysisInput": {"documents": [{"id": name, "language": "en", "text": text}]}}
```

```bash
python projects/p3/intake_assistant.py pii --azure --limit 2
python projects/p3/intake_assistant.py pii --azure
```

Now look at what it found, one category at a time, before you decide what to mask. What does the claims team need in order to work? What
doesn't it need? Then write `note()`, and test it: search your notes for the names and account digits that you know are on the forms. The
notes go to the team. A call's transcript stays with its recording.

```bash
python projects/p3/intake_assistant.py pii
```

> [!WARNING]
> `projects/p3/saved` now holds every traveler's name. The names are made up, but treat them like real ones: `.gitignore` keeps that folder
> out of your fork.

**Check yourself:** is any account digit left in a note? Can the claims team still do its work with what's left?

## 9. Step 6: Complete, and only once

Now join it all in `complete()`, first for the 240 packs, then for all the claims of 2026. The order matters:

1. **Fill what the records hold.** If a claim has no bag tag but names its report, the report look-up has the tag. Nobody has to ask the
   traveler. On a pack, the report number isn't one of the form's fields: look for it in `form_text()`.
2. **One claim per bag.** Take the claims in the order they were filed. A second claim on the same bag tag joins the first. You combine it,
   and you never reject it.
3. **Ask for the rest.** Use your rules from step 1 again. What's still missing, only the traveler can send. Your draft says what to ask for.

Decide what "complete at the first submission" means before you count, and write it down. Then hold your share against the bar.

```bash
python projects/p3/intake_assistant.py complete
```

For the packs, you can also check your verdicts: `bag_claims` has the claim's own record, by `pack_id`. If the two ever differ, find out why.

**Check yourself:** does every claim end in exactly one group? Is a claim that needed the traveler's second try in the share or not, and does
your page say so?

## 10. Step 7: The hand-off

Write `drafts()`: one draft for each pack and for each baggage call. Every draft has these fields:

| # | Field | What it holds |
|---|---|---|
| 1 | `claim`, `pack` | The claim number and the pack. Empty for a call |
| 2 | `state` | One of the four states below |
| 3 | `fields` | What the claims team works from |
| 4 | `total_usd` | The receipts' total in US dollars, if every currency is known |
| 5 | `damage` | What the photo shows, once photos arrive with a claim number |
| 6 | `call` | For a call: its ID, and what the traveler needs |
| 7 | `check_by_person` | The fields that a person checks, each with its reason |
| 8 | `missing` | What the traveler has to send |
| 9 | `combined_with` | The claim that this one joins |
| 10 | `notes` | The form's text, without the personal data |

A draft gets the first state that fits:

| # | State | When |
|---|---|---|
| 1 | `combined` | It joins a claim that's already filed |
| 2 | `waiting on the traveler` | Something is missing that only the traveler can send |
| 3 | `a person checks first` | Nothing is missing, but at least one field needs a person |
| 4 | `ready today` | Everything is there, and no field is in doubt |

A call gives no bank details, so they're missing on its draft. There's one exception to the order: a call that doesn't lead to exactly one bag
report goes to a person first, because until then nobody knows what's missing.

Then write `handoff()`. It sends each draft to the draft-claim store with `api().post("/baggage/claims", ...)`, and with an idempotency key,
as in Lesson 5.5. Test the store as well: send one draft twice, then send one with the status `approved`. What does it answer?

Last, write `report()`: the five answers from section 2, each one yes, partly or not yet, with its numbers, and then what this test can't
tell. `handoff()` saves it, and writes `claims.jsonl`:

```bash
python projects/p3/intake_assistant.py handoff
```

**Check yourself:** is there one draft for every pack and every baggage call? Do the four states add up? Is there any way for your script to
approve or pay a claim?

## 11. Your one page

Write `projects/p3/memo.md` for someone who has two minutes:

1. **The answer**, in the first two lines: does it reach nine in ten, or doesn't it? Then one line of evidence.
2. **Your five answers**, one line each.
3. **One chart**: the claims as filed and the same claims with your assistant, bars from zero, with the bar of 90%. `matplotlib` is in your
   environment. Save the picture as a PNG in `projects/p3`, and put it on the page.
4. **What the test can't tell you**, in plain words.
5. **What you'd change, and what you need** from the Director of Baggage Services.

Promise only what you measured. The go-live decision is on June 30, and your page is what it starts from.

## 12. Push, check the box, clean up

In the root of your fork, run the check. It looks for your four files, and for data files, keys and saved answers that shouldn't go up:

```bash
python projects/p3/check_submission.py
```

Repair what it lists until it says `ready to push`. Then commit and push:

```bash
git add projects/p3
git status
git commit -m "Project 3: Nexa Air's baggage claim intake assistant"
git push
```

Last, go to Lesson P3.2 and check the box **I've pushed my notebook**. That opens the solution and the story for the Director of Baggage
Services. Projects aren't graded. This one is yours, for your portfolio.

Lessons P3.3 and P3.4 don't need your lab, so you can clean up now. This deletes the whole group `rg-ai103-lab` without asking, your analyzers
of Module 9 included:

```bash
python labs/lab_env.py cleanup
```

Wait for the last line, `nothing left from the labs`. Your code, your saved results and your page stay on your computer.

## 13. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `Step ... isn't written yet` | That's the starter. Write the parts marked `TODO` for that step |
| 2 | `... isn't in the root of your fork`, or `... has no form of ...` | A saved result of Modules 7 to 9 is missing. Section 3 names its lab, and what to run first for Lab 9.5 |
| 3 | `... isn't in your fork yet` | A script of an earlier lab is missing. Never had it? Sync your fork, as in section 3. Renamed or deleted it on your computer? Run `git restore` with its path, in the root of your fork |
| 4 | `... isn't there yet. Run this step with --azure` | Nothing is saved for this step so far. Run it with `--azure --limit 2` first |
| 5 | `FOUNDRY_PROJECT_ENDPOINT isn't set` | A new terminal window doesn't know it. Set it again, as in section 3 |
| 6 | `Azure answered 401` or `403`, or in step 4 an error with code 401 or 403 | Run `az login` again. If setup is only minutes old, wait up to ten minutes for your role |
| 7 | `NotFoundError` with code 404, in step 4 | If your mini is new, wait five minutes and try again. If it isn't, check that it's there, and that it's called `gpt-5.4-mini`, like `DEPLOYMENT` in the starter |
| 8 | `BadRequestError` with code 400, and `schema` in the text | In a strict schema, every field is in `required`, and `additionalProperties` is `False` (Lab 4.2) |
| 9 | You changed `screen()`, `personal()` or the call's schema or instructions, and some answers stay the same | The starter asks Azure only for what isn't saved yet, so the ones from `--limit 2` stay old. Delete that step's file in `projects/p3/saved`, then run it with `--azure` again. That costs the same once more |
| 10 | `422` from the draft-claim store | It takes drafts only. That's right |
| 11 | The check finds a data file or a key | Move the file out of the fork, or take the key out of your code. Sign in with `az login` instead |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
