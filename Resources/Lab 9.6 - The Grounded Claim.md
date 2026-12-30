<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 9.6: The Grounded Claim

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 9.6

Get documents ready for two readers. For search, turn the baggage policy into markdown, cut it into chunks and push them into your index. For an
agent, turn ten claim packs into ten claims, with the place on the page for every field that has a single value. Then let the agent write a note,
and check it against the page. This lab costs less than half a dollar.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 9.1, 9.5 |
| 2 | [Run document search on the baggage policy](#2-run-document-search-on-the-baggage-policy) | 9.6.3 |
| 3 | [Run it on one claim pack](#3-run-it-on-one-claim-pack) | 9.6.4 |
| 4 | [Cut the policy into chunks, push them into your index](#4-cut-the-policy-into-chunks-push-them-into-your-index) | 9.6.3 |
| 5 | [Create the claim-pack analyzer, run ten packs](#5-create-the-claim-pack-analyzer-run-ten-packs) | 9.6.4 |
| 6 | [Check the grounding](#6-check-the-grounding) | 9.6.4, 9.6.5 |
| 7 | [Give one claim to the agent](#7-give-one-claim-to-the-agent) | 9.6.5 |
| 8 | [Clean up](#8-clean-up) | 9.6.7 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the policy, the packs, the analyzer and the agent on December 21, 2026, on a Mac, in a project of our own, once each. The numbers under
> "ours" come from that run. On December 26, we ran the commands of sections 2 to 7 again, this time with section 4, and the cleanup of the
> analyzers. For section 4, we used a small index made for it, once with vectors and once without, on a Basic search service in place of the
> Free one. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- **From Lab 9.5:** the analyzers `l95_claim_form` and `l95_receipt`, and the folder `.cu_cache`.
- **From Lab 9.1:** the index `nexa-ops` on your Free search service, for section 4 only. With the vectors of Lab 9.2 in it, your chunks get
  theirs, too.
- The scripts `notebooks/lesson_9_6_cu_rag.py` and `notebooks/lesson_9_6_push_chunks.py`. Not in your fork yet? Open your fork on GitHub, click
  **Sync fork**, then **Update branch**, and run `git pull`.
- About an hour, setup not counted.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Is your lab from Lab 9.5 still there? Then go to the variables. If you've cleaned up since, set it up again. It can take 15 minutes or more when
Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. A new lab needs the mini and the embedding model:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show --deployment-name gpt-5.4-mini -g rg-ai103-lab -n <name> --query properties.provisioningState --output tsv`.

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name text-embedding-3-small --model-name text-embedding-3-small --model-version 1 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Set the variables in this terminal window, with your own names. The first one is the `projectEndpoint` from setup. The other two are for section 4.
`<your-search-service>` is your Free service of Lab 9.1. If it's in another group, put that group in the place of `rg-ai103-lab`:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
$env:SEARCH_ENDPOINT = "https://<your-search-service>.search.windows.net"
$env:SEARCH_ADMIN_KEY = az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
export SEARCH_ENDPOINT="https://<your-search-service>.search.windows.net"
export SEARCH_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
```

**Only in a new lab:** map both models and create the two analyzers of Lab 9.5 again. That's free:

```bash
python notebooks/lesson_7_5_cu_analyze.py defaults
python notebooks/lesson_9_5_extract.py defaults
python notebooks/lesson_9_5_extract.py create
```

**No index `nexa-ops` anymore?** Bring it back with sections 2 to 4 of Lab 9.1 and its `push` command, or leave out section 4 of this lab. The
other sections don't need it.

**What it costs, before your first paid call.** You pay Content Understanding for each page, and the models for their tokens. Every result is kept
in `.cu_cache`, so a second run doesn't pay again:

| # | Step | Ours, at list price |
|---|---|---|
| 1 | Section 2: the policy, three pages, read twice with the script | 4 cents |
| 2 | Section 3: document search on one pack, four files | 4 cents |
| 3 | Section 5: ten packs, 25 files | 23 to 31 cents |
| 4 | The embeddings and the agent's note | Less than a cent |

The policy once more by hand, in section 2, adds a few cents at most. A Free search service costs nothing. The prices are those of Lab 9.5, for
East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026.

## 2. Run document search on the baggage policy

### By hand, in the Studio

1. Open [contentunderstanding.ai.azure.com](https://contentunderstanding.ai.azure.com), and sign in. Isn't your lab's resource connected yet? Open
   the settings, click **+ Add resource**, choose it, and click **Next**. Leave the box **Enable autodeployment for required models if no defaults
   are available** empty, because you make your deployments yourself, and click **Save**.
2. On the Studio's home page, open the prebuilt analyzers, and choose document search, `prebuilt-documentSearch`. Switch
   **Auto run** off first, and choose the version `2025-11-01`. A sample is already there. Upload
   `Datasets/documents/policy/baggage-policy.pdf` instead, and run it. Three pages cost a few cents at most.
3. Open the tab **Markdown**, and find "Carry-on bags". How do you see now that it's a heading? ________________________________
4. Read the summary. What does it leave out that a traveler would ask for? ________________________________

### With the script

This reads the same policy twice, as plain text and with document search. Then it cuts the markdown into chunks and embeds them:

```bash
python notebooks/lesson_9_6_cu_rag.py rag --save cu_rag_run.json
```

```bash
python -c "import json; r = json.load(open('cu_rag_run.json', encoding='utf-8')); [print(k, r[k]['structure']) for k in ('plain_text', 'markdown')]; print(r['markdown']['summary'])"
```

| # | Look at | Plain text, ours | Markdown, ours | Yours, both |
|---|---|---|---|---|
| 1 | Paragraphs | 66 | 66 | ________ |
| 2 | Headings | 0 | 19 | ________ |
| 3 | Page headers left in the text | 3 | 0 | ________ |

Compare the start of both. The first one is the plain text:

```bash
python -c "import json; r = json.load(open('cu_rag_run.json', encoding='utf-8')); print(r['plain_text']['markdown'][:420]); print('-' * 60); print(r['markdown']['markdown'][:420])"
```

## 3. Run it on one claim pack

```bash
python notebooks/lesson_9_6_cu_rag.py pack PK-001 --save pack_run.json
python -c "import json; [print(f['file'], '|', f['summary']) for f in json.load(open('pack_run.json', encoding='utf-8'))['files']]"
```

Read the summary of the form. Would you know from it how much the traveler claims?

My answer: ________________________________________________________________

## 4. Cut the policy into chunks, push them into your index

Section 2 has cut the markdown already. Look at the chunks:

```bash
python -c "import json; [print(d['id'], '|', d['title'], '| pages', d['pages']) for d in json.load(open('cu_rag_run.json', encoding='utf-8'))['index']['documents']]"
```

We got sixteen. Each one carries the path of headings above it, its page numbers and its source. Now push them into `nexa-ops`:

```bash
python notebooks/lesson_9_6_push_chunks.py push
```

You should see `16 of 16 chunks in nexa-ops`. The script adds a field for the page numbers to your index, `pages`, because the index of Lab 9.1 has
none. Then ask for something in the policy:

```bash
python notebooks/lesson_9_6_push_chunks.py ask "What does a complete claim include?"
```

It prints the first three results. The whole policy is in your index too, as one document from Lab 9.1, so it can come up next to its chunks. Open
the PDF at the page that a chunk names.

| # | Look at | Yours |
|---|---|---|
| 1 | The first chunk in the results | ________________________________ |
| 2 | Its page. Is the text there? | ________________________________ |

## 5. Create the claim-pack analyzer, run ten packs

This analyzer looks at a file first, decides what kind it is, and sends it on to the analyzer for that kind:

```bash
python notebooks/lesson_9_6_cu_rag.py create --save claim_pack_run.json
python -c "import json; print(json.load(open('claim_pack_run.json', encoding='utf-8')))"
```

You should see `ready`, and each category with its analyzer: forms go to `l95_claim_form`, receipts to `l95_receipt`. Creating it costs nothing. Now
the first ten packs, 25 files, each in its own call:

```bash
python notebooks/lesson_9_6_cu_rag.py claims --save cu_claims_run.json
```

This counts the kinds of files, and lists for each pack what a person has to check: empty fields, and fields under 0.80.

```bash
python -c "import json, collections; P = json.load(open('cu_claims_run.json', encoding='utf-8'))['packs']; print(collections.Counter(f['category'] for p in P for f in p['parts'])); [print(p['pack'], [(t['where'], t['field'], t['why']) for t in p['merged']['to_check']]) for p in P]"
```

| # | Look at | Ours | Yours |
|---|---|---|---|
| 1 | Files seen as claim forms | 10 | ________ |
| 2 | Files seen as receipts | 15 | ________ |
| 3 | PK-001: what a person has to check | the bag tag, and the currency of two of the three receipts | ________________________ |

Check row 3 on the pages in `Datasets/documents/claims/PK-001/`. Is something really missing, or could you read it yourself?

My answer: ________________________________________________________________

## 6. Check the grounding

Every field with a single value carries the file, the page and the region it was read from. The list `Items` is the exception: our script keeps
its values, but not the confidence and region of each item, so check the items on the form yourself. Let's see if the grounding is right for the
amount on the form of PK-001. This cuts the region out of the scan, and saves it as `grounding.png`:

```bash
python -c "import json; from PIL import Image; f = json.load(open('cu_claims_run.json', encoding='utf-8'))['packs'][0]['merged']['claim']['AmountClaimed']; g = f['grounding'][0]['region']; print(f['value'], f['confidence'], f['file'], g); Image.open('Datasets/documents/claims/' + f['file']).crop((g[0] - 40, g[1] - 10, g[4] + 40, g[5] + 10)).resize((620, 156)).save('grounding.png')"
```

Open `grounding.png`. Do you see the number that the command printed? Then try `Flight` or `ClaimNumber` in place of `AmountClaimed`. A scan gives its
regions in pixels. A PDF gives them in inches, so this command works for the `.png` files only.

## 7. Give one claim to the agent

The agent gets the values of PK-001 and the markdown of the policy. It writes a note for the claims team, with a field name behind each value and a
section of the policy behind each rule:

```bash
python notebooks/lesson_9_6_cu_rag.py agent PK-001 --save claim_note_run.json
```

Read the note, then the trail that leads back to the pages:

```bash
python -c "import json; r = json.load(open('claim_note_run.json', encoding='utf-8')); print(r['note'], '\n'); [print(t['cited'], '|', t['value'], '|', t['confidence'], '|', t['file'], [g['page'] for g in t['grounding']]) for t in r['trace']]; print(r['policy_sections_cited'])"
```

Ours cited eight fields and three sections. Yours can cite others, or write a name in a way that the script doesn't find. Now be the person who checks.
Take one value and one rule from the note:

| # | From the note | Where it leads | Is it there? |
|---|---|---|---|
| 1 | A value: ____________________ | ____________________ | ________ |
| 2 | A rule: ____________________ | ____________________ | ________ |
| 3 | A sentence you can't trace: ____________________ | ____________________ | ________ |

## 8. Clean up

**Step 1, the analyzers.** The first command deletes the claim-pack analyzer, the second one the two analyzers of Lab 9.5:

```bash
python notebooks/lesson_9_6_cu_rag.py cleanup
python notebooks/lesson_9_5_extract.py cleanup
```

A `status` of `204` means that it's gone. An analyzer that was never there gives `204`, too.

**Step 2, your index.** You can leave the chunks where they are. If you'd rather take them out again, run this. Only the field `pages`
stays in the index, empty:

```bash
python notebooks/lesson_9_6_push_chunks.py remove
```

**Step 3, your lab.** Cleanup deletes the whole group `rg-ai103-lab` without asking: the models, and also the search service and the storage of Lab
9.1 if they're in it. Lab 10.3 goes on with them. They cost next to nothing, so keep the group if you do that lab soon. Otherwise clean up now. Lab
9.1 brings everything back when you need it. Wait for the last line, `nothing left from the labs`:

```bash
python labs/lab_env.py cleanup
```

**Keep on your computer:** the folder `.cu_cache`, `forms_run.json` and `receipts_run.json`, for Project 3, and `media_run.json` from Lab 9.1.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, a sign-in error, or a `KeyError` with `FOUNDRY_PROJECT_ENDPOINT` | See rows 1 to 4 of section 8 in Lab 4.1 |
| 2 | `HTTPError: 401` or `HTTPError: 403` | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 3 | `400` in `claim_pack_run.json`, with a word on an analyzer or a model | The analyzers of Lab 9.5 or the two mappings are missing. Run the three commands for a new lab in section 1, then `create`. Does the third one stop with `HTTPError: 409`? See row 7 of section 8 in Lab 9.5 |
| 4 | `HTTPError: 404` from `claims` or `agent` | The claim-pack analyzer isn't there. Run `create` |
| 5 | `KeyError: 'result'` | The service gave no result after six tries. Is the mini called `gpt-5.4-mini`? Then run the command again: finished files aren't sent twice |
| 6 | `KeyError` with `SEARCH_ENDPOINT` or `SEARCH_ADMIN_KEY` | The variables live in one terminal window. Set them again in this one |
| 7 | `GET /indexes/nexa-ops: 404` or `403` | The index isn't on the service you named, or the key belongs to another one. See "No index" in section 1 |
| 8 | `push` says `without vectors` | That's not an error. Your index doesn't have the vectors of Lab 9.2, so `ask` searches by keyword |
| 9 | You changed something, and the result stays the same | It comes from `.cu_cache`. Set the variable `CU_CACHE` to another folder name while you try things, and leave `.cu_cache` as it is, for Project 3 |
| 10 | Setup, a deployment or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 to 3 of section 7 in Lab 2.2 |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
