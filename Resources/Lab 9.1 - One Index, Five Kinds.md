<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 9.1: One Index, Five Kinds

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 9.1

The control center wants one place to look, for the manuals and for everything else that tells what happened on the ramp. Put Nexa Air's
documents, photos, calls and clips into one index, on a search service that costs nothing. This lab costs about 20 cents, all of it for turning
the photos, calls and clips into text.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 7.5 |
| 2 | [Upload the documents to your own container](#2-upload-the-documents-to-your-own-container) | 9.1.3, 9.1.5 |
| 3 | [Create a Free search service](#3-create-a-free-search-service) | 9.1.3, 9.1.5 |
| 4 | [Build the data source, the index and the indexer](#4-build-the-data-source-the-index-and-the-indexer) | 9.1.4, 9.1.5 |
| 5 | [Turn photos, calls and clips into text, and push them](#5-turn-photos-calls-and-clips-into-text-and-push-them) | 9.1.6 |
| 6 | [Check the counts and the storage](#6-check-the-counts-and-the-storage) | 9.1.6, 9.1.6a, 9.1.7 |
| 7 | [Clean up](#7-clean-up) | 9.1.9, 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the script commands of sections 2 to 6 on December 21, 2026, on a Mac, with a search service and a storage account of our own. The
> numbers under "ours" come from those runs. On December 26, we did the portal steps of section 4, too. We also ran sections 2 to 6
> again, with the `az` commands as they stand here, but on a Basic search service, because our one Free service was in use. Every count was the
> same. We haven't tried anything here on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The photos, calls and clips in `Datasets/media/`. `python generate_data.py` downloads them as its last step. Skipped it? Run
  `python generate_data.py --extras-only`.
- Three scripts in `notebooks/`: `lesson_9_1_ingest.py`, `lesson_9_1_media_to_text.py`, and `lesson_7_5_cu_analyze.py` from Lab 7.5. Not in
  your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- About an hour. A good part of it is waiting for Azure.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Set up your lab in Azure. If an earlier lab and its mini are still there, go on with the costs below. Setup can take 15 minutes or more when
Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`, and gives you the **Foundry User** role. Deploy the mini, because Content Understanding writes
its descriptions with it:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show --deployment-name gpt-5.4-mini -g rg-ai103-lab -n <name> --query properties.provisioningState --output tsv`.

What it costs, in US dollars. We read these prices on Azure's price list for East US 2 on December 23, 2026. Today's are on the pricing pages
for [Azure AI Search](https://azure.microsoft.com/pricing/details/search/),
[Content Understanding](https://azure.microsoft.com/pricing/details/content-understanding/) and
[Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/):

| # | What | Price | In this lab |
|---|---|---|---|
| 1 | The Free search service | Nothing | Nothing, however long it stays |
| 2 | Photos, calls and clips into text, section 5 | $0.36 an hour of audio, $1 an hour of video, $1 for a million tokens of contextualization, and the mini's tokens | About $0.20, each time you run `analyze` |
| 3 | A storage account with 1 MB in it | About 2 cents a month for a whole GB | Far less than a cent |

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 9.1 - One Index, Five Kinds.md` in your fork.

## 2. Upload the documents to your own container

You need a storage account. If you still have the one from Lab 4.6 or 7.5, take it, and skip the first command. Storage names can't have a hyphen,
so take your `<name>` without it, for example `ai103lab1234abcd`. That's `<your-storage>` from here on. If you skipped setup,
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your `<name>`.

Create the account with its keys off, and give yourself the role that writes to it. The first command may warn that TLS1_0 and TLS1_1 are
retired. Yours asks for TLS1_2, so that's fine:

```bash
az storage account create -g rg-ai103-lab -n <your-storage> -l eastus2 --sku Standard_LRS --kind StorageV2 --min-tls-version TLS1_2 --allow-blob-public-access false --allow-shared-key-access false --tags program=AI-103 purpose=lab
```

```bash
az role assignment create --assignee $(az ad signed-in-user show --query id --output tsv) --role "Storage Blob Data Contributor" --scope $(az storage account show -g rg-ai103-lab -n <your-storage> --query id --output tsv)
```

The second command can take some minutes to come back: ours needed five. After that, the role can take up to ten minutes to work. Meanwhile, set
the address of your storage account in this terminal window:

**Windows**

```powershell
$env:STORAGE_ACCOUNT_URL = "https://<your-storage>.blob.core.windows.net"
```

**Mac and Linux**

```bash
export STORAGE_ACCOUNT_URL="https://<your-storage>.blob.core.windows.net"
```

Look at what goes in: `Datasets/documents/policy/` holds the policy library, and `Datasets/documents/maintenance/` the maintenance and
ground-equipment documents. Open one of each. Then upload all 96:

```bash
python notebooks/lesson_9_1_ingest.py upload
```

It creates the container `m9-search-content`, and ends with `uploaded 96 files to m9-search-content`. If you get
`AuthorizationPermissionMismatch` instead, your role isn't active yet. Wait up to ten minutes, and run it again.

### Look at it in the Azure portal

1. Open [portal.azure.com](https://portal.azure.com). On its home page, click **Resource groups**, then `rg-ai103-lab`, then your storage account.
2. In the menu, open **Data storage**, and click **Containers**, then `m9-search-content`.
3. You see the folders `maintenance` and `policy`. Does the portal say that you don't have permission instead? The account's keys are off, so the
   portal needs your role: click **Switch to Microsoft Entra user account**, and give the role up to ten minutes.
4. Open `maintenance`, and find `MX-041.pdf`.

## 3. Create a Free search service

You can have one Free service per subscription. This shows whether you already have one, and in which group:

```bash
az resource list --resource-type Microsoft.Search/searchServices --query "[?sku.name=='free'].[name, resourceGroup]" --output tsv
```

If it prints nothing, create yours. The name must be unique in all of Azure, so take your `<name>` with `-free` behind it. That's
`<your-search-service>` from here on:

```bash
az search service create -g rg-ai103-lab -n <your-search-service> -l eastus2 --sku free --tags program=AI-103 purpose=lab
```

If it prints a service, use that one, as long as it has room: the Free tier takes three indexes, three indexers and three data sources. Its name
is your `<your-search-service>`, and its group takes the place of `rg-ai103-lab` in the next command.

Now the two variables for this service. A Free service has no managed identity, and our scripts sign in to it with its admin key. The key goes
from Azure straight into the variable. Don't write it into a file:

**Windows**

```powershell
$env:SEARCH_ENDPOINT = "https://<your-search-service>.search.windows.net"
$env:SEARCH_ADMIN_KEY = "$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
```

**Mac and Linux**

```bash
export SEARCH_ENDPOINT="https://<your-search-service>.search.windows.net"
export SEARCH_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
```

The service has to reach your container, too. Without an identity, it needs something in its hand, and here that's a shared access signature:
a link that can only read and list, and that runs out. It can live for seven days at most. This prints a time six days from now:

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

## 4. Build the data source, the index and the indexer

Read `INDEX_FIELDS`, `DATA_SOURCE` and `INDEXER` in `notebooks/lesson_9_1_ingest.py`. They're the three things you're about to create. The
teams will want to filter by title one day. What does the schema say about that, and what would you have to do?

My answer: ________________________________________________________________

Create them. A new indexer runs right away, and `status` waits until it's done:

```bash
python notebooks/lesson_9_1_ingest.py create
python notebooks/lesson_9_1_ingest.py status --save indexer_run.json
```

This prints the run, and what it left in the index:

```bash
python -c "import json; r = json.load(open('indexer_run.json', encoding='utf-8')); l = r['lastResult']; print(l['status'], '|', l['itemsProcessed'], 'processed,', l['itemsFailed'], 'failed |', l['startTime'], 'to', l['endTime'], '|', r['facets']['by_type'])"
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | Status of the run | success | ________________ |
| 2 | Items processed, and failed | 96 and 0 | ________________ |
| 3 | How long it took | 49 seconds | ________________ |
| 4 | Policy documents in the index | 36 | ________________ |
| 5 | Maintenance documents in the index | 60 | ________________ |

Does your run say something other than `success`? Open `indexer_run.json`: `errorMessage` says why.

### The same in the Azure portal

1. On the home page of the [Azure portal](https://portal.azure.com), click **Resource groups**, then `rg-ai103-lab`, then your search service.
2. Close the block **Essentials**, and click the tab **Usage**. How many of your three indexes are taken? ________
3. In the menu, open **Search management**, and click **Indexers**, then `nexa-ops-docs`.
4. The tab **Execution history** shows a chart, and under it a list: every line is one run. Find yours, with 96 under **Docs succeeded**. Do you
   still have the service tomorrow? Then come back, and look at the new line on top. How many documents did that run read? ________

> [!IMPORTANT]
> Keep `indexer_run.json` in the root of your fork. It also has a list called `warnings`, and Lab 9.3 opens it.

The indexer now runs once a day by itself, until your signature runs out. From then on, its runs fail. That does no harm: the index stays as it
is.

## 5. Turn photos, calls and clips into text, and push them

The indexer can't read these. Content Understanding describes them in words, and your own code pushes the words in. Set your project's endpoint
in this window, with the `projectEndpoint` from setup. If you skipped setup, it's
`https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
```

The analyzers ask for a model by a name of their own. `defaults` tells your resource which deployment that is. If you did this in Lab 7.5 and
haven't cleaned up since, skip it. It's free:

```bash
python notebooks/lesson_7_5_cu_analyze.py defaults
```

**The next command is the one that costs money, about 20 cents.** It took us about three minutes, and prints a line for each file:

```bash
python notebooks/lesson_9_1_media_to_text.py analyze --save media_run.json
```

> [!IMPORTANT]
> Keep `media_run.json`, too. If you ever rebuild the index, you push from this file and don't pay again.

First count: all 52 should have succeeded. Then read what became of a photo, a call and a clip:

```bash
python -c "import json; print(sum(i['status'] == 'Succeeded' for i in json.load(open('media_run.json', encoding='utf-8'))['items']), 'of 52')"
```

```bash
python -c "import json; M = {i['id']: i.get('contents') for i in json.load(open('media_run.json', encoding='utf-8'))['items']}; [print(k, '|', M[k][0]['summary']) for k in ('SCN-006', 'CALL-08')]; [print('CLIP-1 from', c['startTimeMs'] / 1000, 's |', c['summary']) for c in M['CLIP-1'] if c['startTimeMs'] is not None and c['summary']]"
```

Open the photo, `Datasets/media/images/scenes/SCN-006.jpg`, next to its paragraph. Which word would a ramp worker type to find this photo, and is it
in there?

My answer: ________________________________________________________________

Now push. This costs nothing:

```bash
python notebooks/lesson_9_1_media_to_text.py push media_run.json --save push_run.json
```

It prints a line for each batch. In every line, `http` should be 200, and `ok` the same number as `sent`. Ours sent 25, 25 and 6.

## 6. Check the counts and the storage

```bash
python notebooks/lesson_9_1_ingest.py stats --save index_stats.json
python -c "import json; s = json.load(open('index_stats.json', encoding='utf-8')); print(s['facets']['by_type'], '| all:', s['facets']['total'], '|', round(s['storageSize'] / 1048576, 2), 'MB of', round(s['storageQuota'] / 1048576), 'MB')"
```

| # | What to count | Ours | Yours |
|---|---|---|---|
| 1 | Photos | 40 | ________ |
| 2 | Calls | 10 | ________ |
| 3 | Clips, as segments | 6 | ________ |
| 4 | All documents, with the 96 from the container | 152 | ________ |
| 5 | Storage, of 50 MB | 0.3 MB | ________ |

Your clips may fall into a few more or fewer segments. The storage can lag behind by some minutes, so if it says 0, ask again later.

Last, does it find things? This asks for "baggage belt", first in everything and then in the clips only:

```bash
python notebooks/lesson_9_1_ingest.py search --save first_search.json
python -c "import json; r = json.load(open('first_search.json', encoding='utf-8')); [print(k, '|', d['title'], '|', d['source_type'], '|', d['start_seconds']) for k in ('every_kind', 'clip_filter') for d in r[k]['top'][:3]]"
```

| # | What to look for | Ours | Yours |
|---|---|---|---|
| 1 | The first three, of every kind | `MX-041.pdf`, `CLIP-1.mp4 segment 3`, `CALL-08.mp3` | ________________________________ |
| 2 | With the filter, the clip and its second | `CLIP-1.mp4 segment 3`, 19.16 | ________________________________ |

Your first three can be others, because your photos and calls have other words than ours. On a Basic service, they can differ too: it scores
each part of the index on its own.

Play the clip, `Datasets/media/clips/CLIP-1.mp4`, from that second. Is it the right place?

My answer: ________________________________________________________________

### Ask in the Azure portal

1. Open your search service from the portal's home page, as in section 4. In the menu, open **Search management**, and click **Indexes**, then
   `nexa-ops`.
2. How many documents does it hold? Compare the number with your own count above: ________
3. Click the tab **Fields**. Which fields are filterable? ________________________________
4. Go to the tab **Search explorer**, type `baggage belt`, and click **Search**. Are the first three titles the same as from
   the command? ________
5. Click **View**, and choose **JSON view**. Clear the box, paste this, and click **Search**. It's the question with the filter:

   ```json
   {
     "search": "baggage belt",
     "filter": "source_type eq 'clip'",
     "select": "title, source_type, start_seconds",
     "count": true
   }
   ```

## 7. Clean up

**Are you going on with this module in the next days?** Then keep all of it. Labs 9.2 to 9.4 and Lab 9.6 use this index, and Lab 10.3 uses the container.
Nothing here costs money by the hour. If your signature has run out by then, make a new one with the end of section 3.

If you'd rather start fresh later, you can. Sections 2 to 4, `push` and a new setup bring everything back in half an hour, and `media_run.json`
saves you the 20 cents.

**Otherwise clean up now.** The first command removes the indexer, the data source and the index. The second one deletes the whole group
`rg-ai103-lab` without asking, with the search service, the storage account and the mini:

```bash
python notebooks/lesson_9_1_ingest.py cleanup
```

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`. If you used a Free service in another group, it stays, and only
your three objects in it are gone.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1, 3 and 4 of section 8 in Lab 4.1 |
| 2 | `KeyError` with `STORAGE_ACCOUNT_URL`, `SEARCH_ENDPOINT` or `SEARCH_ADMIN_KEY` | The variable isn't set in this terminal window. See sections 2 and 3 |
| 3 | `KeyError: 'AZURE_STORAGE_CONNECTION_STRING'` from `create` | It's `SEARCH_BLOB_CONNECTION` that isn't set. See the end of section 3 |
| 4 | `AuthorizationPermissionMismatch` from `upload`, or `You do not have the required permissions` from the signature | Your storage role isn't active yet. Wait up to ten minutes. The keys of your storage account are off, so `--auth-mode key` doesn't help |
| 5 | `uploaded 0 files`, or `FileNotFoundError` with `Datasets` in the path | The data or the media isn't there. Run `python generate_data.py` in the root of your fork |
| 6 | The search service can't be created in East US 2, for example `InsufficientResourcesAvailable` | The region is full, as it was for us on December 21. Use `-l eastus`. The rest stays the same |
| 7 | `401` or `403` with `/datasources/` or `/indexes/` in the line | The admin key is missing, or it belongs to another service. Set both search variables again |
| 8 | `Credentials provided in the connection string are invalid or have expired` | Make a new signature with the end of section 3, run `cleanup`, and then `create`. That empties the index, so if you had already done the `push` of section 5, do it again |
| 9 | `HTTPError: 401` or `403` from `analyze` | Your **Foundry User** role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 10 | `HTTPError: 400` or `404` from `analyze`, or `Failed` in the line of every file | Check that your deployment is called `gpt-5.4-mini`, and run `defaults` again |
| 11 | `not pushed` from `push`, `'NoneType' object is not subscriptable` in section 5, or fewer than 52 succeeded | A file didn't make it. `push` names it and sends the rest. To get this file in, too, run `analyze` once more, for another 20 cents, and then `push` |
| 12 | `throttled on every try` after `not pushed` | The service was busy six times in a row. Wait a few minutes before you run `analyze` again |
| 13 | `'http': 404` and `'ok': 0` in the lines of `push` | The index isn't there. Run `create`, then `push` again |
| 14 | `400` with `/indexes/nexa-ops` in the line, from `create`, after Lab 9.2 | The index already has the vectors of Lab 9.2, and `create` doesn't know them. You don't need `create` then. To start over, run `cleanup` first |
| 15 | Setup, the mini's deployment or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 to 3 of section 7 in Lab 2.2 |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
