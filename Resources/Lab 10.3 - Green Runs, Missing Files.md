<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 10.3: Green Runs, Missing Files

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 10.3

Fare answers lost their footing on May 17, and the indexer said success. Find out what it kept quiet about. Then build a small copy of your own index,
lock two documents on purpose, and see which of your checks notices. Your search service is a Free one, so this lab costs less than a cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 9.1 |
| 2 | [Find every failure in the May runs](#2-find-every-failure-in-the-may-runs) | 10.3.3, 10.3.4, 10.3.8 |
| 3 | [Get your container and your search service ready](#3-get-your-container-and-your-search-service-ready) | 9.1 |
| 4 | [Build the check copy, and read its health](#4-build-the-check-copy-and-read-its-health) | 10.3.5, 10.3.6 |
| 5 | [Score the fifty questions](#5-score-the-fifty-questions) | 10.3.7 |
| 6 | [Lock one part each way](#6-lock-one-part-each-way) | 10.3.5 |
| 7 | [Check freshness, and score again](#7-check-freshness-and-score-again) | 10.3.5, 10.3.7 |
| 8 | [Clean up](#8-clean-up) | 1.4.8, 9.1 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the scripts of sections 4 to 7 on December 21, 2026, on a Mac, with a Free search service and a storage account of our own, and the numbers under
> "ours" come from those runs. On December 24, we followed sections 3 to 8 as they stand here, after sections 2 and 3 of Lab 9.1, on a Basic service,
> because our one Free service was taken. On December 26, we did the portal steps of section 6, too. Not done yet: the other portal steps, the cleanup
> of the whole lab, and anything on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- **From Lab 9.1:** the container `m9-search-content` with its 96 documents, and your Free search service. You don't need the index `nexa-ops`. Section 3
  shows what to do if you've cleaned up since.
- Three new scripts in `notebooks/`: `lesson_10_3_indexer_monitor.py`, `lesson_10_3_index_health.py` and `lesson_10_3_relevance_check.py`. Not in your
  fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- About an hour. Section 2 needs no Azure.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

What it costs, in US dollars. We read the storage price on Azure's price list for East US 2 on December 23, 2026:

| # | What | Price | In this lab |
|---|---|---|---|
| 1 | The Free search service | Nothing | Nothing, however long it stays |
| 2 | Your storage account, with 1 MB in it | About 2 cents a month for a whole GB | Far less than a cent |

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 10.3 - Green Runs, Missing Files.md` in your fork.

## 2. Find every failure in the May runs

Three indexers ran all through May 2027. This section reads their log, so everybody gets the same numbers. Look at the log, and then at the policy
library's indexer the way most teams do, by the status of its runs:

```bash
python notebooks/lesson_10_3_indexer_monitor.py load
python notebooks/lesson_10_3_indexer_monitor.py status_by_day
```

One run of the policy library wasn't a success. Would you have worried about this indexer in May?

My answer: ________________________________________________________________

Now count the documents instead of the runs, and read the errors of all three indexers:

```bash
python notebooks/lesson_10_3_indexer_monitor.py failed_by_run
python notebooks/lesson_10_3_indexer_monitor.py errors
```

| # | What to read | Yours |
|---|---|---|
| 1 | Policy library: runs in May, and runs with status `success` | ________________________________ |
| 2 | Policy library: runs with failed documents, and how many documents each time | ________________________________ |
| 3 | When it started, and the status of those runs | ________________________________ |
| 4 | The error, in your own words | ________________________________ |
| 5 | The other failure in the log, and its indexer | ________________________________ |

Next, the source against the index, and the fare scores of Lab 10.2 against the failures:

```bash
python notebooks/lesson_10_3_indexer_monitor.py freshness
python notebooks/lesson_10_3_indexer_monitor.py two_dates
```

Last, the three checks that you'd run after every indexer run: failed documents, missing files, and the labeled score. The first two answer from the
log. The third needs an index, and you'll do it yourself in section 5:

```bash
python notebooks/lesson_10_3_indexer_monitor.py checks
```

| # | What to compare | Yours |
|---|---|---|
| 1 | Alerts in May, if you only watch the status of the runs | ________________ |
| 2 | Alerts in May, if you watch the failed documents | ________________ |
| 3 | The first time each one rings | ________________________________ |

Who should have heard about it, and what would you have asked them for?

My answer: ________________________________________________________________

## 3. Get your container and your search service ready

Sign in, and look for what Lab 9.1 left. The second command prints your storage account, and the third one your Free search service with its group:

```bash
az login
az storage account list -g rg-ai103-lab --query "[].name" --output tsv
az resource list --resource-type Microsoft.Search/searchServices --query "[?sku.name=='free'].[name, resourceGroup]" --output tsv
```

These are your `<your-storage>` and your `<your-search-service>`. This should say `true`:

```bash
az storage container exists --account-name <your-storage> -n m9-search-content --auth-mode login --query exists --output tsv
```

**Something is missing?** Do this first: `python labs/lab_env.py setup`, then sections 2 and 3 of Lab 9.1. They upload the 96 documents, create the Free
service, and set all four variables, so you can go on with the room check below. You don't need the rest of that lab.

**All there?** Then set the variables in this terminal window. If your Free service is in another group, put that in place of `rg-ai103-lab`:

**Windows**

```powershell
$env:STORAGE_ACCOUNT_URL = "https://<your-storage>.blob.core.windows.net"
$env:SEARCH_ENDPOINT = "https://<your-search-service>.search.windows.net"
$env:SEARCH_ADMIN_KEY = "$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
```

**Mac and Linux**

```bash
export STORAGE_ACCOUNT_URL="https://<your-storage>.blob.core.windows.net"
export SEARCH_ENDPOINT="https://<your-search-service>.search.windows.net"
export SEARCH_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
```

The signature from Lab 9.1 has most likely run out, so make a new one. This prints a time six days from now:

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

This should say `True`:

```bash
python -c "import os; print('sig=' in os.environ['SEARCH_BLOB_CONNECTION'])"
```

**Is there room?** A Free service holds three indexes, three indexers and three data sources. This lab adds one of each, so there can be two at most
in each of these lists:

```bash
python -c "import os, requests; [print(k, [i['name'] for i in requests.get(os.environ['SEARCH_ENDPOINT'] + '/' + k + '?api-version=2026-10-01', headers={'api-key': os.environ['SEARCH_ADMIN_KEY']}).json()['value']]) for k in ('indexes', 'indexers', 'datasources')]"
```

## 4. Build the check copy, and read its health

Read `INDEXER_DEF` in `notebooks/lesson_10_3_index_health.py`. How many failed documents does this indexer put up with before a run fails?

My answer: ________________________________________________________________

`build` makes a data source, an index and an indexer. Their names start with `l10`, and your own index stays as it is. Then `status` asks the
indexer how it's doing, and `stats` asks the index. `build` waits for the first run, and prints nothing until it's done. That took us two minutes:

```bash
python notebooks/lesson_10_3_index_health.py build
python notebooks/lesson_10_3_index_health.py status
python notebooks/lesson_10_3_index_health.py stats
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | `status` of the indexer, at the top | running | ________________ |
| 2 | `status` of its last run | success | ________________ |
| 3 | Items processed, and failed | 96 and 0 | ________________ |
| 4 | Warnings: how many, and on what kind of file | 18 | ________________ |
| 5 | `documentCount` and `vectorIndexSize` | 96 and 0 | ________________ |

The statistics are collected from time to time, so the count can lag behind. If it says 0, ask again after some
minutes. Ours said 0 right after `build`, and 96 two minutes later.

**The metrics.** Open your search service in the [Azure portal](https://portal.azure.com), and select the **Monitoring** tab on its **Overview** page. It
charts search latency, queries per second and throttled queries. Keep the page open, because you haven't asked anything yet. The documents that
your indexer has processed are a metric, too. This adds them up for the last three hours, split into failed and not:

```bash
az monitor metrics list --resource $(az resource list --name <your-search-service> --resource-type Microsoft.Search/searchServices --query "[0].id" --output tsv) --metrics DocumentsProcessedCount --dimension Failed --aggregation Total --interval 1h --offset 3h --query "value[0].timeseries[].{failed: metadatavalues[0].value, documents: data[].total}"
```

You get one number for each hour. We got 96 in the last one, under `"failed": "False"`, and no entry for `"True"`.

## 5. Score the fifty questions

These are the labeled questions of Lab 9.2, and this is your baseline. Take it before you change anything:

```bash
python notebooks/lesson_10_3_relevance_check.py run --save relevance_before.json
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | `recall_at_5` | 0.4067 | ________________ |
| 2 | `ndcg_at_5` | 0.5572 | ________________ |

Now go back to the **Monitoring** tab. It can take some minutes until your fifty questions show up, and with an index this small, both
can be 0, as ours were:

| # | The metric | Yours |
|---|---|---|
| 1 | Search latency, on average | ________________ |
| 2 | Throttled queries, in percent | ________________ |

Would you plan a bigger service from these two numbers? Remember who else uses the machines under a Free one.

My answer: ________________________________________________________________

## 6. Lock one part each way

Read `reproduce` in the script. It copies a part of the May fare policy, locks the copy with a password that nobody keeps, uploads it to the
folder `l10/` of your container, and runs the indexer. What will the run say about a file that it can't open?

My guess: ________________________________________________________________

Each command can take about five minutes, because a Free service doesn't let you start two runs in a row. Keep the window open. First the
indexer as it is:

```bash
python notebooks/lesson_10_3_index_health.py reproduce
```

Then the strict way. `--strict` sets `failOnUnprocessableDocument` to true, and locks a second part:

```bash
python notebooks/lesson_10_3_index_health.py reproduce --strict
```

| # | What to read in the answer | The first way | The strict way |
|---|---|---|---|
| 1 | `status` of the last run | ________________ | ________________ |
| 2 | `itemsProcessed` and `itemsFailed` | ________________ | ________________ |
| 3 | Does anything name a locked file, and where? In the strict way, it can be either of the two | ________________ | ________________ |

### Both runs in the Azure portal

1. On the home page of the [Azure portal](https://portal.azure.com), click **Resource groups**, then the group of your search service, then the
   service. In the menu, open **Search management**, and click **Indexers**, then `l10-ops-docs`.
2. Find your last two runs in the tab **Execution history**, under the chart. The newest is on top, so that's the strict one. Isn't it there yet?
   Click **Refresh**.
3. Click the status of each one, and read its page to the end. Is there a table? Then move it to the right, too, because not every column fits:

| # | The run | Its status in the list | What it says about a file |
|---|---|---|---|
| 1 | The first way | ________________ | ________________________________ |
| 2 | The strict way, on top | ________________ | ________________________________ |

Which of the two would have woken somebody up on May 17? And what happens to the other new files on that day, in the strict way?

My answer: ________________________________________________________________

## 7. Check freshness, and score again

This lists every file in your container, and looks for it in the check copy:

```bash
python notebooks/lesson_10_3_index_health.py freshness
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | Files in the container, and documents in the index | 98 and 97 | ________________ |
| 2 | Which file is missing from the index? | | ________________________________ |
| 3 | What stands under `.pdf`, at the end? | | ________________________________ |
| 4 | How many files stand under `.png`? | 18 | ________________ |

Your container now holds two locked copies of fare policy parts, and the indexer can't read either one. How far will the score of the fifty
questions fall?

My guess: ________________________________________________________________

```bash
python notebooks/lesson_10_3_relevance_check.py run --save relevance_after.json
python notebooks/lesson_10_3_relevance_check.py compare relevance_before.json relevance_after.json
```

Surprised? This counts how many files of each folder have a label:

```bash
python notebooks/lesson_10_3_relevance_check.py label_sources
```

There's a second reason, too. You locked copies, and the unlocked originals are still in the check copy, so even a labeled fare question would
have kept its score here. At Nexa Air, the new edition was there only as locked files, and none of it reached the index. Write one question
that would have caught that on May 17, and the document that should come first. Which team at Nexa Air could give you nine more?

My answer: ________________________________________________________________

## 8. Clean up

**Step 1, today:** the check copy and your two locked files. If your indexer from Lab 9.1 still runs once a day, it would read them, too. The first
command removes them, and the second one looks again:

```bash
python notebooks/lesson_10_3_index_health.py cleanup
python notebooks/lesson_10_3_index_health.py copies
```

You should see `"in_container": []` and `"in_nexa_ops": []`. Your own index and your 96 documents are still there.

**Step 2, your lab.** Lab 10.4 needs only your Foundry resource, and no later lab needs this container. Nothing here costs money by the hour, so if you do
Lab 10.4 in the next days, keep all of it. Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, with the storage account, and with
the search service if it's in there:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, or a sign-in error | See rows 1 and 4 of section 8 in Lab 4.1 |
| 2 | `FileNotFoundError` with `Datasets` in the path | The data isn't there. Run `python generate_data.py` in the root of your fork |
| 3 | `KeyError` with the name of a variable | The variables live in one terminal window. Set them again in this one, with section 3 |
| 4 | `KeyError: 'AZURE_STORAGE_CONNECTION_STRING'` | From `build`, it's `SEARCH_BLOB_CONNECTION` that isn't set. See the end of section 3 |
| 5 | `AuthorizationPermissionMismatch`, or `You do not have the required permissions` | Your storage role from Lab 9.1 is missing or new. Its command is in section 2 of that lab, and it can take up to ten minutes to work |
| 6 | `401` or `403` with `/indexes/` or `/datasources/` in the line | The admin key is missing, or it belongs to another service. Set both search variables again |
| 7 | A word on a quota or a limit from `build` | There's no room for a fourth index, indexer or data source. Is the index `l94-ops` from Lab 9.4 still there? You don't need it anymore. Delete it, or another one that you don't need, in the Azure portal, on the page of your search service |
| 8 | `Credentials provided in the connection string are invalid or have expired` | Make a new signature with section 3, and run `build` again |
| 9 | `run: still throttled` | The service refused ten times. Wait five minutes, then run the same command again |
| 10 | `/indexers/l10-ops-docs/status: 404` | The check copy isn't there. Run `build` first |
| 11 | The metrics stay empty | They lag behind by some minutes. Look again at the end of the lab |
| 12 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
