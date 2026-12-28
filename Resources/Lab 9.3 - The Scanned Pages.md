<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 9.3: The Scanned Pages

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 9.3

Some questions got no good answer in Lab 9.2, whatever the mode. Find out why in your own index, build a flow that reads scanned pages, and
measure what that changes. This lab needs a search service that costs money by the hour. Do it in one sitting, delete the service at the end,
and it costs about 15 cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 9.1, 9.2 |
| 2 | [Find the empty documents in your own index](#2-find-the-empty-documents-in-your-own-index) | 9.3.3 |
| 3 | [Create the short-lived Basic service](#3-create-the-short-lived-basic-service) | 9.3.6 |
| 4 | [Run the flow without OCR, and score it](#4-run-the-flow-without-ocr-and-score-it) | 9.3.6 |
| 5 | [Add the OCR indexer, and score again](#5-add-the-ocr-indexer-and-score-again) | 9.3.5, 9.3.6 |
| 6 | [Tag and filter the equipment](#6-tag-and-filter-the-equipment) | 9.3.7 |
| 7 | [Clean up, today](#7-clean-up-today) | 9.3.9, 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the script commands of sections 2, 4, 5 and 6 on December 21, 2026, on a Mac, on services of our own. The numbers under "ours" come from
> those runs. On December 26, we did the portal steps of section 2, too. We also ran sections 1 to 6 again, with the `az`
> commands as they stand here. Every count was the same, and the recall differed by about two points at most. We haven't tried anything here on
> Windows or Linux.

## 1. Before you start

- From Lab 9.1: the index `nexa-ops` on your Free search service, the container `m9-search-content`, and the file `indexer_run.json`. You don't
  need the vectors of Lab 9.2.
- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Three scripts in `notebooks/`: `lesson_9_3_find_empty.py`, `lesson_9_3_skillset.py` and `lesson_9_3_custom_skill.py`. Not in your fork yet?
  Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- About an hour and a quarter in one piece.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Sign in, and look for your Free service and your storage account:

```bash
az login
az search service list -g rg-ai103-lab --query "[].name" --output tsv
az storage account list -g rg-ai103-lab --query "[].name" --output tsv
```

**Are they gone?** Then you've cleaned up since Lab 9.1. Do its sections 1 to 4 again. They cost next to nothing, and this lab doesn't need the
photos, calls and clips.

**Is your Free service in another group?** Then this list doesn't show it, but it's still there. In the first command with `admin-key` below, put
its group in the place of `rg-ai103-lab`.

What it costs, in US dollars. We read these prices on Azure's price list for East US 2 on December 23, 2026. Today's are on the pricing pages
for [Azure AI Search](https://azure.microsoft.com/pricing/details/search/) and
[Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/):

| # | What | Price | In this lab |
|---|---|---|---|
| 1 | **The Basic search service** | **$0.101 an hour, used or not.** About $2.40 a day | $0.10 to $0.15, from section 3 to section 7 |
| 2 | Taking the images out of the files | $1 for a thousand images | 18 scanned pages: 2 cents each time you run `create` with OCR |
| 3 | OCR | Free for 20 documents a day for each indexer | 18 scanned pages: nothing |
| 4 | Embeddings | About $0.02 for a million tokens | Less than a tenth of a cent |

Do everything that takes time before the clock starts. If you still have the embedding deployment from Lab 9.2, skip this command. Your `<name>`
is what `az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name text-embedding-3-small --model-name text-embedding-3-small --model-version 1 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Set three variables in this terminal window. They point to your **Free** service first:

**Windows**

```powershell
$env:SEARCH_ENDPOINT = "https://<your-search-service>.search.windows.net"
$env:SEARCH_ADMIN_KEY = "$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
$env:OPENAI_ENDPOINT = "https://<name>.openai.azure.com"
```

**Mac and Linux**

```bash
export SEARCH_ENDPOINT="https://<your-search-service>.search.windows.net"
export SEARCH_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
export OPENAI_ENDPOINT="https://<name>.openai.azure.com"
```

The new service will need a signature of its own for your container, as in Lab 9.1. `<your-storage>` is the name of your storage account.
This prints a time six days from now:

```bash
python -c "import datetime as d; print((d.datetime.now(d.timezone.utc) + d.timedelta(days=6)).strftime('%Y-%m-%dT%H:%MZ'))"
```

Put that time in the place of `<expiry>`:

**Windows**

```powershell
$env:SEARCH_BLOB_CONNECTION = "ContainerSharedAccessUri=https://<your-storage>.blob.core.windows.net/m9-search-content?$(az storage container generate-sas --account-name <your-storage> -n m9-search-content --permissions rl --expiry <expiry> --https-only --auth-mode login --as-user --output tsv);"
```

**Mac and Linux**

```bash
export SEARCH_BLOB_CONNECTION="ContainerSharedAccessUri=https://<your-storage>.blob.core.windows.net/m9-search-content?$(az storage container generate-sas --account-name <your-storage> -n m9-search-content --permissions rl --expiry <expiry> --https-only --auth-mode login --as-user --output tsv);"
```

This checks that the signature is in there, without printing it. It should say `True`. If it says `False`, the command above has printed an error,
and section 8 has it:

```bash
python -c "import os; print('sig=' in os.environ['SEARCH_BLOB_CONNECTION'])"
```

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 9.3 - The Scanned Pages.md` in your fork.

## 2. Find the empty documents in your own index

This asks your Free service for every maintenance document, and checks each one's text. It changes nothing:

```bash
python notebooks/lesson_9_3_find_empty.py --save empty_docs.json
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | `maintenance`: the documents | 60 | ________ |
| 2 | `empty_count`: the ones without any text | 18 | ________ |
| 3 | `empty_by_type`: what kind of files they are | All `.png` | ________________ |
| 4 | `only_empty_count`: questions that only an empty document could answer, of 50 | 15 | ________ |

### The warnings in the Azure portal

Your indexer told you on the first day:

1. On the home page of the [Azure portal](https://portal.azure.com), click **Resource groups**, then `rg-ai103-lab`, then your Free search
   service. In the menu, open **Search management**, and click **Indexers**, then `nexa-ops-docs`.
2. Find the first run, the one with 96 documents. What does it say? ________________
3. Click its status, and scroll down to the warnings. How many are there? ________
4. They stand in one group. Read the line at its top, though the page cuts off the end. What did the indexer keep of these files, and what did it
   skip?

   My answer: ________________________________________________________________

Is your first run no longer in the list? The box **Number of recent runs to show** says 10 at first, so try a higher number. You also kept the
warnings in Lab 9.1. This prints how many there are, and the first one with its whole sentence:

```bash
python -c "import json; w = json.load(open('indexer_run.json', encoding='utf-8'))['warnings']; print(len(w), 'warnings, for example', w[0]['name'], '|', w[0]['details'])"
```

Now open `Datasets/documents/maintenance/MX-005.png`. You can read it. The run said success, with 0 failed. What would you tell the control center
about that word, success?

My answer: ________________________________________________________________

## 3. Create the short-lived Basic service

The skillset calls your embedding model with the search service's own identity, and a Free service has none. If the Basic service of Lab 9.2 is
still there, with its role, go straight to the variables below.

Take your `<name>` with `-basic` behind it. That's `<your-basic-search-service>`. **The clock starts with this command**, at $0.101 an hour, and
it runs until you've deleted the service in section 7:

```bash
az search service create -g rg-ai103-lab -n <your-basic-search-service> -l eastus2 --sku basic --semantic-search free --identity-type SystemAssigned --tags program=AI-103 purpose=lab
```

It can take ten minutes. Then let its identity use your model:

```bash
az role assignment create --assignee-object-id $(az search service show -g rg-ai103-lab -n <your-basic-search-service> --query identity.principalId --output tsv) --assignee-principal-type ServicePrincipal --role "Cognitive Services OpenAI User" --scope $(az cognitiveservices account show -g rg-ai103-lab -n <name> --query id --output tsv)
```

The role can take up to ten minutes to work. Meanwhile, point the two search variables to the **Basic** service. From here on, every command of this
lab goes there:

**Windows**

```powershell
$env:SEARCH_ENDPOINT = "https://<your-basic-search-service>.search.windows.net"
$env:SEARCH_ADMIN_KEY = "$(az search admin-key show -g rg-ai103-lab --service-name <your-basic-search-service> --query primaryKey --output tsv)"
```

**Mac and Linux**

```bash
export SEARCH_ENDPOINT="https://<your-basic-search-service>.search.windows.net"
export SEARCH_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-basic-search-service> --query primaryKey --output tsv)"
```

While you wait, read `OCR`, `MERGE`, `SPLIT`, `EMBED` and `PROJECTIONS` in `notebooks/lesson_9_3_skillset.py`.

## 4. Run the flow without OCR, and score it

First the "before": text split and embedding only, over all 60 documents as they are:

```bash
python notebooks/lesson_9_3_skillset.py create --no-ocr
python notebooks/lesson_9_3_skillset.py status --save ingest_noocr_run.json
```

`status` waits for the run, and prints the start of its report. This prints the part that counts:

```bash
python -c "import json; r = json.load(open('ingest_noocr_run.json', encoding='utf-8')); [print(n, '|', i['status'], '|', i['itemsProcessed'], 'processed |', len(i['warnings']), 'warnings | errors:', i['errors'][:2]) for n, i in r['indexers'].items()]; print(r['chunks'], 'chunks from', r['documents_with_chunks'], 'documents')"
```

You want `success`, and an empty list of errors. The warnings are the scanned pages again: there's no text to split. If there are errors, or 0
chunks, the role probably isn't active yet. Wait up to ten minutes, and run `create --no-ocr` and `status` again.

Now the fifty questions, with keywords and with hybrid. This takes a few minutes:

```bash
python notebooks/lesson_9_3_skillset.py eval --save eval_before_ocr.json
```

Fill in the column "without OCR" of the table in section 5. What do you expect OCR to do to the recall, and to the best documents found?

My guess: ________________________________________________________________

## 5. Add the OCR indexer, and score again

`create` without the option starts over with an empty index, and this time it builds the OCR indexer, too. Run it once today, because OCR is free
for 20 documents a day, and you have 18:

```bash
python notebooks/lesson_9_3_skillset.py create
python notebooks/lesson_9_3_skillset.py status --save ingest_run.json
```

```bash
python -c "import json; r = json.load(open('ingest_run.json', encoding='utf-8')); [print(n, '|', i['status'], '|', i['itemsProcessed'], 'processed |', len(i['warnings']), 'warnings | errors:', i['errors'][:2]) for n, i in r['indexers'].items()]; print(r['chunks'], 'chunks from', r['documents_with_chunks'], 'documents')"
```

Two indexers ran this time: ours processed 42 documents and 18. Look at two of the scanned pages, now that they have words:

```bash
python notebooks/lesson_9_3_skillset.py ocr --doc MX-005 --save ocr_run.json
python notebooks/lesson_9_3_skillset.py ocr --doc MX-043
```

Compare the second one with `Datasets/documents/maintenance/MX-043.png`, word by word. Did OCR get everything right?

My answer: ________________________________________________________________

Then the same fifty questions:

```bash
python notebooks/lesson_9_3_skillset.py eval --save eval_after_ocr.json
```

This puts both runs side by side, without OCR first:

```bash
python -c "import json; [print(i['chunks'], 'chunks from', i['documents_with_chunks'], 'documents | recall:', e['recall_at_5'], '| best in top five:', e['best_in_top5']) for i, e in ((json.load(open(a, encoding='utf-8')), json.load(open(b, encoding='utf-8'))) for a, b in (('ingest_noocr_run.json', 'eval_before_ocr.json'), ('ingest_run.json', 'eval_after_ocr.json')))]"
```

| # | What to compare | Without OCR, ours | Yours | With OCR, ours | Yours |
|---|---|---|---|---|---|
| 1 | Chunks | 84 | ________ | 120 | ________ |
| 2 | Documents with chunks, of 60 | 42 | ________ | 60 | ________ |
| 3 | Recall at five, hybrid | 0.428 | ________ | 0.762 | ________ |
| 4 | Questions with the best document among the first five, hybrid | 35 | ________ | 50 | ________ |

### Look at both indexers in the Azure portal

This time, it's your Basic service:

1. On the portal's home page, click **Resource groups**, then `rg-ai103-lab`, then the Basic service. In the menu, open **Search management**, and
   click **Indexers**. There are two now. How many documents did each one process? ________ and ________
2. In the same menu, click **Skillsets**, then `nexa-mx-ocr-skills`. You see the skills as JSON, the same as in the script. Find the skill that
   calls your model, `text-embedding-3-small`.

## 6. Tag and filter the equipment

A technician wants to see the documents of one kind of equipment only. Every document names it on one line, "Applies to". Read `equipment` in
`notebooks/lesson_9_3_custom_skill.py`: that's the whole rule. This starts the skill on your computer, sends it all 60 documents in the
form an indexer uses, and merges the answers into your index. It costs nothing:

```bash
python notebooks/lesson_9_3_custom_skill.py run --save custom_skill_run.json
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | `with_equipment`: documents that got a tag | 60 | ________ |
| 2 | `scanned_with_equipment`: scanned pages among them | 18 | ________ |
| 3 | `filtered_top5`: the document left with the filter "galley ovens" | `MX-005.png` | ________________ |

This prints all the tags:

```bash
python -c "import json; print(', '.join(json.load(open('custom_skill_run.json', encoding='utf-8'))['equipment_terms']))"
```

Is there one that a technician would never type? Where does it come from? In our first run, there was one, in the second none.

My answer: ________________________________________________________________

Now filter by a tag of your choice, for example this one:

```bash
python notebooks/lesson_9_3_custom_skill.py run --question "daily check" --equipment "belt loaders"
```

### The filter in the Azure portal

1. Open your Basic service from the portal's home page, as in section 5. In the menu, open **Search management**, and click **Indexes**, then
   `nexa-mx-chunks`. In the lesson, it's a copy of these chunks on our Free service, so the index has another name there.
2. In the tab **Search explorer**, click **View**, then **JSON view**. Clear the box, paste this, and click **Search**:

   ```json
   {
     "search": "daily check",
     "filter": "equipment/any(e: e eq 'galley ovens')",
     "select": "title, chunk, equipment",
     "top": 5
   }
   ```

3. Read the text that comes back. Could this search have found the page before OCR? Why, or why not?

   My answer: ________________________________________________________________

## 7. Clean up, today

**Are you doing Lab 9.4 today?** Then don't delete anything yet. Do sections 1 and 2 of Lab 9.4 right now: they copy your chunks with their tags to
the Free service, and then delete the Basic one. If you do Lab 9.4 on another day, delete the service now. Lab 9.4 tells you how to bring the
chunks back.

This only reads. It prints the long ID of every Basic service in your group:

```bash
az search service list -g rg-ai103-lab --query "[?sku.name=='basic'].id" --output tsv
```

You should see one line that ends with your `<your-basic-search-service>`. Delete the service by this ID, and type `y` when it asks:

```bash
az search service delete --ids "<the long ID>"
```

Then list again. This time the command should print nothing. If the line is still there, the service still costs money: delete it again, with
the whole ID. Your Free service isn't in this list, and it stays.

The indexers, the skillsets and the chunks went with it. Close this terminal window, too: its variables point to a service that's gone.

**Are you going on with Labs 9.4 to 9.6 or 10.3 in the next days?** Then keep the Free service, the storage account and the deployments. None of them
costs money by the hour.

**Otherwise clean up everything now.** Cleanup deletes the whole group `rg-ai103-lab` without asking, and a Basic service that's still in it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, or a sign-in error | See rows 1 and 4 of section 8 in Lab 4.1 |
| 2 | `KeyError` with the name of a variable | It isn't set in this terminal window. See section 1, and section 3 for the Basic service |
| 3 | `HTTPError: 404` from `lesson_9_3_find_empty.py` | The index `nexa-ops` isn't on this service. `SEARCH_ENDPOINT` must be your Free service in section 2 |
| 4 | `FileNotFoundError` with `indexer_run.json` | You didn't save it in Lab 9.1. `python notebooks/lesson_9_1_ingest.py status --save indexer_run.json` gets the last run again. It has the warnings only if that run read all the files |
| 5 | `You do not have the required permissions` when you make the signature | You need the role **Storage Blob Data Contributor** on the storage account, from section 2 of Lab 9.1. It can take up to ten minutes to work. The keys of the account are off, so `--auth-mode key` doesn't help |
| 6 | `Credentials provided in the connection string are invalid or have expired` | Make a new signature with section 1, then run `create` again. In section 4, that's `create --no-ocr` |
| 7 | `401` or `403` with `/indexers` or `/indexes/` in the line | The admin key belongs to another service. Set both search variables again: in section 2 to your Free service, from section 3 on to the Basic one |
| 8 | Errors about the skill `embed` in `status`, or `400` from `eval` | The role of the service's identity isn't active yet, or `OPENAI_ENDPOINT` is wrong. Wait up to ten minutes, and run `create` again. In section 4, that's `create --no-ocr` |
| 9 | `free skillset execution quota has been reached` | Your OCR indexer has read 20 documents today. Microsoft's page says that a reset starts the count again: `python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_9_3_skillset as s; s.call('POST', '/indexers/nexa-mx-ocr/reset'); s.call('POST', '/indexers/nexa-mx-ocr/run', ok=(202, 204))"`. We haven't needed it. Otherwise delete the service, and go on tomorrow |
| 10 | Your recall with OCR is far below ours | Look at `documents_with_chunks` in `ingest_run.json`. If it's under 60, a run ended without reading all the files. `status` only reads the report, it doesn't start a run. Look at `errorMessage` and `errors` of both indexers in that file, and do what row 6, 8 or 9 says. Then run `status --save ingest_run.json` and `eval --save eval_after_ocr.json` again |
| 11 | `Address already in use`, or an error with port 7071 | Another program uses the port of the skill, perhaps your own `serve`. Stop it with `Ctrl+C` |
| 12 | The Basic service can't be created in East US 2, for example `InsufficientResourcesAvailable` | The region is full. Use `-l eastus`. The rest stays the same |
| 13 | A deployment, setup or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 and 2 of section 7 in Lab 2.2 |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
