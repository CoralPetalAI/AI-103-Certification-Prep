<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 9.5: Forms, Receipts and Checks

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 9.5

Read one claim pack in layers, then build two analyzers for Nexa Air's claim forms and receipts. You send a sample to Azure, 30 forms and 40
receipts, for less than a dollar. Our saved results fill in the rest, because Project 3 works with all 240 forms and 300 receipts. At the end,
code checks what the analyzers read, and you compare it with a quick script.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 7.5 |
| 2 | [Run read and layout on one pack](#2-run-read-and-layout-on-one-pack) | 9.5.3 |
| 3 | [Map the embedding model, create the two analyzers](#3-map-the-embedding-model-create-the-two-analyzers) | 9.5.4 |
| 4 | [Extract the forms](#4-extract-the-forms) | 9.5.4 |
| 5 | [Extract the receipts, with the checks](#5-extract-the-receipts-with-the-checks) | 9.5.5, 9.5.6 |
| 6 | [Run the baseline, and compare](#6-run-the-baseline-and-compare) | 9.5.5, 9.5.6 |
| 7 | [Clean up](#7-clean-up) | 9.5.9 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of sections 2 to 6 on December 21, 2026, on a Mac, in a project of our own, once each and with all the files. The numbers under "ours"
> come from that run. On December 24, we ran section 2 again, and the 40 receipts of section 6, with these commands. Every number was the same.
> On December 26, we sent the sample to the two analyzers, as you do: the forms took under three minutes, the receipts five. A second run of the
> same files can give a field another confidence. In ours, 7 fields of the 30 forms went to a person in place of 10, none was wrong, and 3 of
> the 40 receipts passed in place of 8. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4.
- The claim packs in `Datasets/documents/claims/`, from `python generate_data.py` in Lesson 1.5. There are 240 folders, `PK-001` to `PK-240`.
- In `notebooks/`: `lesson_9_5_extract.py`, `lesson_9_5_naive_extract.py`, `lesson_9_5_saved_results.py` with our results in
  `lesson_9_5_saved_results.json.gz`, and `lesson_7_5_cu_analyze.py` from Lab 7.5. Not in your fork yet? Open your fork on GitHub, click
  **Sync fork**, then **Update branch**, and run `git pull`.
- About 45 minutes, setup not counted. About 10 of them are waiting.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Set up your lab in Azure. If an earlier lab is still there with the mini and the embedding model, go to the endpoint variable. Setup can take
15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Deploy the mini, because both analyzers run on it:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show --deployment-name gpt-5.4-mini -g rg-ai103-lab -n <name> --query properties.provisioningState --output tsv`.

Deploy the embedding model, too. Neither deployment costs anything while it's idle:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name text-embedding-3-small --model-name text-embedding-3-small --model-version 1 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Set the endpoint variable in this terminal window, with the `projectEndpoint` from setup. If you skipped setup,
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your `<name>`, and your endpoint is
`https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
```

### Your files, and ours

Project 3 needs all 240 forms and all 300 receipts. Sending them all costs five to seven dollars, and about an hour of waiting. So you send a
sample, and our results from the same two analyzers fill in the rest:

| # | What | You send | Ours |
|---|---|---|---|
| 1 | Forms | 30: packs `PK-001` to `PK-026`, and `PK-039`, `PK-053`, `PK-136`, `PK-239` | 210 |
| 2 | Receipts | 40: all of packs `PK-001` to `PK-018`, and of the same last four | 260 |
| 3 | OCR text | Of the same 40 receipts | 260 |

The last four packs add pounds, more totals written by hand, and sums that don't add up. **Put our results in place now,
before your first paid call.** This is free, and takes a second:

```bash
python notebooks/lesson_9_5_saved_results.py fill
```

You should see this, on one line:

```text
730 of our results put in place. Forms: 210 ours, 0 yours, 30 to send. Receipts: 260 ours, 0 yours, 40 to send. OCR text: 260 ours, 0 yours, 40 to send.
```

They're now in the folder `.cu_cache`, where the lesson's script keeps every result. It never sends a file that has a result there, so your runs
send your sample, and join it with ours. So a count over all the files is mostly our run. Your own analyzers read your sample, and you'll count
that on its own in sections 4 and 5.

**Do you want to send every file yourself?** Then leave this command out. The lab then costs about five to seven dollars, with about an hour of
waiting. If you've run it already, `python notebooks/lesson_9_5_saved_results.py remove` takes our results out again, and leaves yours in.

### What it costs

You pay Content Understanding for each page, and the mini for its tokens:

| # | Step | You send | Price |
|---|---|---|---|
| 1 | Section 2: read and layout on one pack, and on one sheet by hand | 7 calls | 3 cents |
| 2 | Section 4: the claim-form analyzer | 30 forms | 27 to 36 cents |
| 3 | Section 5: the receipt analyzer | 40 receipts | 35 to 47 cents |
| 4 | Section 6: read | 40 receipts | 4 cents |

That's about 70 to 90 cents in all. The lower number counts repeated input at the mini's price for cached input, a tenth. The upper one counts
none. The prices are list prices, for East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026: $1
for 1,000 pages with read, $5 for 1,000 pages with layout or fields, $1 for a million tokens of contextualization, and for the mini $0.825 for a
million tokens in and $4.95 for a million out.

Nothing is paid twice, because every finished file is kept in `.cu_cache`. So if a run stops, or you close the window, set the endpoint variable
again and start the same command. It goes on where it stopped.

## 2. Run read and layout on one pack

Pack `PK-001` has a scanned form and three receipts. Open them first, in `Datasets/documents/claims/PK-001/`. Then read the form with OCR
alone, and with layout. Keep the quotes, because PowerShell needs them:

```bash
python notebooks/lesson_9_5_extract.py layers PK-001 --only "read,layout" --save extract_run.json
```

This prints both results: the counts, the words that OCR was least sure of, and the start of the text.

```bash
python -c "import json; r = json.load(open('extract_run.json', encoding='utf-8')); [print(k, r[k]['words'], 'words,', r[k]['lines'], 'lines,', r[k]['tables'], 'tables', sorted((w['confidence'], w['word']) for w in r[k]['low_confidence_words'])[:3], '\n' + r[k]['markdown'][:200]) for k in ('read', 'layout')]"
```

Now the three receipts of the pack, with layout, each one into a file of its own:

```bash
python notebooks/lesson_9_5_extract.py layers PK-001 --file receipt-1.pdf --only layout --save layout_receipt_run.json
python notebooks/lesson_9_5_extract.py layers PK-001 --file receipt-2.png --only layout --save layout_receipt_2_run.json
python notebooks/lesson_9_5_extract.py layers PK-001 --file receipt-3.png --only layout --save layout_receipt_3_run.json
```

| # | Look at | Ours | Yours |
|---|---|---|---|
| 1 | Words and lines on the form | 91 and 14 | ________ |
| 2 | The word with the lowest confidence | Bay, 0.175 | ________ |

On the page, that word is in "Bag tag number". Our OCR read `Bay tag mumber`. What does yours say, and what did layout add to the text?

My answer: ________________________________________________________________

### The same two layers by hand

Now a page with a table and checkboxes, in Content Understanding Studio. It's a sample sheet, and it isn't one of the claims:

1. Open [contentunderstanding.ai.azure.com](https://contentunderstanding.ai.azure.com), and sign in. Isn't your lab's resource connected yet? Open
   the settings, click **+ Add resource**, choose it, and click **Next**. Leave the box **Enable autodeployment for required models if no defaults
   are available** empty, because you make your deployments yourself, and click **Save**.
2. On the Studio's home page, open the prebuilt analyzers, and choose read, `prebuilt-read`. Switch **Auto run** off
   first, and choose the version `2025-11-01`. A sample is already there. Upload `Datasets/samples/itemized-claim-sheet.pdf` instead, and run
   it. This page and the next one cost less than a cent together.
3. Go back, and choose layout, `prebuilt-layout`. The page starts anew: switch **Auto run** off again, choose the version `2025-11-01`, upload
   the same sheet once more, and run it.

| # | Look at | Read | Layout |
|---|---|---|---|
| 1 | Is there a table? | ________ | ________ |
| 2 | Can you tell which box is checked? | ________ | ________ |

## 3. Map the embedding model, create the two analyzers

A new resource knows no model yet, so tell it which deployments to use. You need both commands once for each resource. The first one is from Lab
7.5, and maps the mini. The second one maps the embedding model, and leaves the rest as it is:

```bash
python notebooks/lesson_7_5_cu_analyze.py defaults
python notebooks/lesson_9_5_extract.py defaults --save defaults_run.json
```

Then create the claim-form analyzer and the receipt analyzer:

```bash
python notebooks/lesson_9_5_extract.py create --save create_run.json
python -c "import json; [print(a['analyzerId'], a['status'], a['fields']) for a in json.load(open('create_run.json', encoding='utf-8'))['analyzers']]"
```

You should see `l95_claim_form` and `l95_receipt`, both `ready`. These three commands analyze nothing, so they cost nothing.

Open `notebooks/lesson_9_5_extract.py` and read `CLAIM_FORM_SCHEMA`. Most fields are extracted. Which one is classified, and which one is
generated?

My answer: ________________________________________________________________

## 4. Extract the forms

Start with the form you know. Compare the fields with the page:

```bash
python notebooks/lesson_9_5_extract.py layers PK-001 --only fields --save fields_run.json
python -c "import json; [print(k, f['value'], f['confidence']) for k, f in json.load(open('fields_run.json', encoding='utf-8'))['fields']['fields'].items()]"
```

If they look right, send your sample. The command goes through all 240 forms, sends the 29 that have no result yet, and takes the others from
`.cu_cache`. It prints nothing until it's done, in about three minutes:

```bash
python notebooks/lesson_9_5_extract.py forms --save forms_run.json
```

The script compares eight fields of each form with the claim's own record in your data. A field with a confidence under 0.80 goes on a list for a
person. This prints how many are on that list, then every wrong field, and whether it's on the list:

```bash
python -c "import json; F = json.load(open('forms_run.json', encoding='utf-8')); L = {(r['pack'], r['field']) for r in F['review']}; print(len(F['forms']), 'forms,', len(L), 'fields for a person'); [print('wrong:', o['pack'], o['format'], k, 'on the list:', (o['pack'], k) in L) for o in F['forms'] for k, v in o['fields'].items() if not v['right']]"
```

| # | Count | Ours | Yours |
|---|---|---|---|
| 1 | Forms | 240 | ________ |
| 2 | Fields for a person, of 1,920 | 124 | ________ |
| 3 | Wrong fields | 2, both on scanned forms | ________ |
| 4 | Wrong fields that aren't on the list | 0 | ________ |

210 of these forms are from our run. This counts your own 30:

```bash
python notebooks/lesson_9_5_saved_results.py sample
```

| # | Count, for your 30 forms | Ours, the same 30 | Yours |
|---|---|---|---|
| 1 | Fields for a person, of 240 | 10 | ________ |
| 2 | Wrong fields | 2 | ________ |

## 5. Extract the receipts, with the checks

Now the receipts: 40 go to Azure, and 260 come from our run. This is the longest wait of the lab, about five minutes:

```bash
python notebooks/lesson_9_5_extract.py receipts --save receipts_run.json
```

After the extraction, `check_receipt` looks at each receipt: is there a total, is the currency known, do the lines and the tax add up, and is
each field that a payment uses at 0.80 or more? A receipt that passes is converted to US dollars by `to_usd`. The others go to a person, with the
reasons. This counts them. One receipt can have several reasons:

```bash
python -c "import json, collections; R = json.load(open('receipts_run.json', encoding='utf-8'))['receipts']; print(len(R), 'receipts,', sum(not r['to_person'] for r in R), 'paid'); print(collections.Counter(x.split(':')[0] for r in R for x in r['to_person'])); print(collections.Counter(r['currency'] for r in R))"
```

| # | Count | Ours | Yours |
|---|---|---|---|
| 1 | Receipts that pass every check | 57 | ________ |
| 2 | Receipts for a person | 243 | ________ |
| 3 | Reason: low confidence | 181 | ________ |
| 4 | Reason: no currency | 62 | ________ |
| 5 | Reason: the lines don't add up | 14 | ________ |

And your own 40:

```bash
python notebooks/lesson_9_5_saved_results.py sample
```

| # | Count, for your 40 receipts | Ours, the same 40 | Yours |
|---|---|---|---|
| 1 | Pass every check | 8 | ________ |
| 2 | For a person | 32 | ________ |

That's a careful pipeline, and it leaves people a lot of work. What would you look at, before you change a bar?

My answer: ________________________________________________________________

## 6. Run the baseline, and compare

The quick script needs the OCR text of every receipt. Reading your 40 is the last paid step:

```bash
python notebooks/lesson_9_5_extract.py read --save read_run.json
python notebooks/lesson_9_5_naive_extract.py read_run.json --save naive_run.json
```

It prints how many totals it found. Ours: `273 of 300 receipts: a total found`. Which ones did it miss?

```bash
python -c "import json; print([r['id'] for r in json.load(open('naive_run.json', encoding='utf-8'))['receipts'] if r['total_usd'] is None])"
```

Most of ours are receipts with a total written by hand. Look at one of them, `Datasets/documents/claims/PK-053/receipt-2.png`. On the page, the
number stands beside the word TOTAL. Then print what OCR made of it, and look for the number again:

```bash
python -c "import json; print(next(r['markdown'] for r in json.load(open('read_run.json', encoding='utf-8'))['receipts'] if r['id'] == 'PK-053/receipt-2'))"
```

Now open `naive_total` in `notebooks/lesson_9_5_naive_extract.py`. Why does it miss this total?

My answer: ________________________________________________________________

The other mistakes are harder to see, because the quick script reports a number and stays silent. This prints the first five receipts where the
pipeline read another currency, with both results. Those up to `PK-018` are your own:

```bash
python -c "import json; n = {r['id']: r for r in json.load(open('naive_run.json', encoding='utf-8'))['receipts']}; P = json.load(open('receipts_run.json', encoding='utf-8'))['receipts']; [print(p['id'], '| quick script:', n[p['id']]['total_usd'], 'USD | pipeline:', p['total'], p['currency']) for p in [r for r in P if r['currency'] in ('EUR', 'GBP')][:5]]"
```

| # | Count | Quick script, ours | Pipeline, ours | Pipeline, yours |
|---|---|---|---|---|
| 1 | Totals reported or paid | 273 | 57 | ________ |
| 2 | Of these, right and in US dollars | 234 | 57 | ________ |
| 3 | Sent to a person | 0 | 243 | ________ |

We counted row 2 against the true value of every receipt, which isn't in your data. Check yours by hand. This prints the receipts that the
pipeline paid:

```bash
python -c "import json; [print(r['id'], r['total'], r['currency'], r['total_usd']) for r in json.load(open('receipts_run.json', encoding='utf-8'))['receipts'] if not r['to_person']]"
```

Take three, and start with your own packs, `PK-001` to `PK-018`. Did fewer than three of yours pass? Then take the rest from other packs on the
list. Compare each one with its page:

| # | Receipt | On the page | Paid, in US dollars |
|---|---|---|---|
| 1 | ____________________ | ____________________ | ____________________ |
| 2 | ____________________ | ____________________ | ____________________ |
| 3 | ____________________ | ____________________ | ____________________ |

## 7. Clean up

**Are you doing Lab 9.6 today? Then keep the lab and both analyzers**, because Lab 9.6 sends files to them. They cost nothing while they're idle.
Run this step at its end.

Otherwise delete the two analyzers now. Lab 9.6 makes them again with one free command:

```bash
python notebooks/lesson_9_5_extract.py cleanup
```

It prints a `status` for each one: `204` means that it's gone. An analyzer that was never there gives `204`, too.

Then the lab. Cleanup deletes the whole group `rg-ai103-lab` without asking, and everything in it. If your search service of Lab 9.1 is in that
group too, and you want to keep its index, wait with this until after Lab 9.6. Wait for the last line, `nothing left from the labs`:

```bash
python labs/lab_env.py cleanup
```

**Keep these on your computer:** `forms_run.json`, `receipts_run.json` and the folder `.cu_cache`, for Project 3. Lab 9.6 uses `.cu_cache`, too.
Git leaves it out of your commits.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, a sign-in error, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, or `ConnectionError` with `Failed to resolve` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `FileNotFoundError` with `Datasets` in the path, `StopIteration`, or `Datasets/documents/claims isn't here` | You aren't in the root of your fork, or the claim packs aren't there yet. Run `python generate_data.py` in the root |
| 3 | `HTTPError: 401` or `HTTPError: 403` | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 4 | `HTTPError: 400` from `defaults` | A deployment isn't there yet, or has another name. The first command needs `gpt-5.4-mini`, the second one `text-embedding-3-small`. See section 1 |
| 5 | `HTTPError: 400` from `forms` or `receipts` | Is your embedding model only minutes old? Then the service may not see it everywhere yet. Wait five minutes, and run the same line again: it goes on where it stopped |
| 6 | `HTTPError: 400` from `create` | The resource doesn't know both models yet. Run both `defaults` commands of section 3, then `create` |
| 7 | `HTTPError: 409` from `create`, or `failed` in the place of `ready` | `409`: an analyzer is there already, and `create` stopped at it, so the other one may be missing. For `409` and for `failed`: run `cleanup`, both `defaults` commands, then `create`. This is free, and your results stay in `.cu_cache` |
| 8 | `HTTPError: 404` from `forms`, `receipts` or `layers` | The analyzer isn't in this resource. Run `create`. In a new lab, run both `defaults` commands first |
| 9 | A run seems to hang, or takes much longer than here | It prints nothing until it's done, and it waits when the service is busy. In a second window, with your environment on, the `fill` command of section 1 says how many files are left to send. If our results weren't in place yet, the run now uses them |
| 10 | `KeyError: 'result'` from `layers`, all eight fields of one form wrong, or the reason `not analyzed` for a receipt | The service gave no result for that file after six tries. Is the mini called `gpt-5.4-mini`? Then repeat the command: only those files are sent again |
| 11 | You changed an analyzer, and the results stay the same | They come from `.cu_cache`, and Project 3 needs that folder as it is. Set the variable `CU_CACHE` to another folder name, and try your change on one file, with `layers`: `forms` would send all 240 again |
| 12 | The mini's or the embedding model's deployment, setup or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 to 3 of section 7 in Lab 2.2. For the embedding model, 20 units are enough |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
