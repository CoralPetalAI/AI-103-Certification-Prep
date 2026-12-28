<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 6.3: The Trace and the Tiles

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 6.3

Every call of a model costs something, takes time, and passes the safety filters. Trace your own app, look at Nexa Air's
dry run of March 2027, and put it all on four tiles. The model costs about three cents, and the logs nothing: this lab stays far below the free 5 GB a month.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Trace the loop](#2-trace-the-loop) | 6.3.3 |
| 3 | [Read it back](#3-read-it-back) | 6.3.3, 6.3.4 |
| 4 | [Redo the dry run's analytics](#4-redo-the-dry-runs-analytics) | 6.3.4, 6.3.5 |
| 5 | [Send the jailbreak prompts](#5-send-the-jailbreak-prompts) | 6.3.6 |
| 6 | [Build the four tiles](#6-build-the-four-tiles) | 6.3.7 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the scripts of this lab on December 19, 2026, on a Mac, in a project of our own, and the numbers under "ours" come from those runs. The short
> commands that start with `python -c` are newer. On December 24, we ran sections 2 to 6 again with these commands, and built the four tiles in
> the portal as section 6 says. We tried the commands on a Mac only, not on Windows or Linux. The steps on the page **Logs**, at the end of section 3,
> follow Microsoft Learn. In our runs, the script asked that query.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Three new files in `notebooks/`: `lesson_6_3_trace_app.py`, `lesson_6_3_dryrun_analytics.py` and `dashboard.kql`. Not in your fork yet? Open your
  fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- The scripts of Labs 6.1 and 6.2, in the same folder. The tracing loads them, with the changes you've made.

Section 4 needs only the data, no Azure. You can do it first, or alone.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Set up your lab in Azure. If an earlier lab and its mini are still there, go to the endpoint variable. Setup can take 15 minutes or more
when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Deploy the mini:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show --deployment-name gpt-5.4-mini -g rg-ai103-lab -n <name> --query properties.provisioningState --output tsv`.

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

**Application Insights.** Your traces need a place to go. Do section 3 of Lab 4.6: its three commands create a workspace and Application
Insights, and connect them to your project. Have you cleaned up since that lab? Then do it again, because cleanup deleted all three. The
list at the end of that section must show a line with `AppInsights`.

To read the traces back, the script needs the ID of your Application Insights. Set it in the same window:

**Windows**

```powershell
$env:APPINSIGHTS_RESOURCE_ID = az monitor app-insights component show -g rg-ai103-lab -a <name>-insights --query id --output tsv
```

**Mac and Linux**

```bash
export APPINSIGHTS_RESOURCE_ID=$(az monitor app-insights component show -g rg-ai103-lab -a <name>-insights --query id --output tsv)
```

Check it. This must print a long line that starts with `/subscriptions/`:

```bash
python -c "import os; print(os.environ['APPINSIGHTS_RESOURCE_ID'])"
```

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 6.3 - The Trace and the Tiles.md` in your fork.

## 2. Trace the loop

Open `notebooks/lesson_6_3_trace_app.py` and find `setup()` and `traced_call()`. Which lines put the tokens on the span? Then trace the loop of Lab 6.2 on the first four compensation questions:

```bash
python notebooks/lesson_6_3_trace_app.py trace --questions 4 --run lab1 --save loop_run.json
```

`--run lab1` is a name you choose. It goes on every trace, so your queries can find these ones again. Do you run the command a second
time? Then take a new name, such as `lab2`, here and in every command after it. Otherwise your tiles count both runs.

The script prints an entry for each question: the ID of its trace, and the number of critiques.

It uses the Azure Monitor OpenTelemetry Distro, the same ready-made package as in Lab 5.6. For a new app of your own, Microsoft recommends the newer
[Microsoft OpenTelemetry Distro](https://learn.microsoft.com/azure/azure-monitor/app/opentelemetry-enable). There, you don't set the sampling ratio in
the call. You set two environment variables, always both: `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`. This lab works as it is.

## 3. Read it back

Application Insights needs two to five minutes to show your spans. Wait three, then ask for them. This runs the queries in
`notebooks/dashboard.kql`:

```bash
python notebooks/lesson_6_3_trace_app.py readback --run lab1 --save traces_readback.json
```

The answer is long. This prints it with one line for each row:

```bash
python -c "import json; [print(name.upper(), *rows, '', sep='\n') for name, rows in json.load(open('traces_readback.json', encoding='utf-8')).items() if isinstance(rows, list)]"
```

Only `[]`, or fewer than four traces? Wait two more minutes, and do both commands again. Still nothing after ten minutes, and you created your
Application Insights only today? Then the first spans may be lost. It happened to us on December 24, in a run a quarter of an hour after we had
created it. A run four minutes later arrived. Do section 2 again with a new name, such as `lab2`, and use that name from here on.

Then fill in the tokens. You can type into the fields of the PDF:

| # | Step | Calls, ours | Yours | Tokens in, ours | Yours | Tokens out, ours | Yours |
|---|---|---|---|---|---|---|---|
| 1 | `draft` | 4 | ______ | 5,925 | ______ | 838 | ______ |
| 2 | `critique` | 5 | ______ | 8,645 | ______ | 456 | ______ |
| 3 | `revise` | 2 | ______ | 3,920 | ______ | 548 | ______ |

No line for `revise`? Then your critiques kept every draft. Your counts can differ from ours: our second run had six critiques and three
revisions.

`ONE_TRACE` holds the spans of the first question, in the order they started. The lines whose `name` starts with `chat` are the model calls, and
each line with `POST` is a request that went over the network. A result of `429` there means that the mini was at its limit, and the
script tried again. How long did the whole question take, and which step took most of it?

My answer: ________________________________________________________________

Now ask for the same trace yourself, in the Azure portal. This prints the query, with your run's name in it. Is your run not called `lab1`? Then
change the name in the command:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_6_3_trace_app as app; print(app.parse_kql(app.HERE / 'dashboard.kql')['one_trace'].replace('{service}', app.SERVICE).replace('{run}', 'lab1'))"
```

1. Open the [Azure portal](https://portal.azure.com). On its home page, click into the search box at the top, type your `<name>-insights`,
   and open it.
2. In its menu, open **Monitoring**, if it's closed, and click **Logs**. Does a window with example queries open? Close it.
3. At the top right, switch from **Simple mode** to **KQL mode**. KQL is short for Kusto Query Language. Like SQL, it asks questions of tables.
4. Paste the query. The time range covers the last 24 hours, and that's right for a run of today. Is yours older? Set its date. Then click
   **Run**.

You should see the spans of `ONE_TRACE` again, as a table. Which line of the query picks its columns?

My answer: ________________________________________________________________

Foundry has a page of its own for traces, **Traces**, and Lesson 5.6 opened it. It's made for agents. For the steps of this lab, which
your own code named, you ask in **Logs**.

## 4. Redo the dry run's analytics

Four questions tell you little about real traffic. The dry run of March 2027 has 4,000 conversations, and its spans are in your data. This
needs no model and no Azure:

```bash
python notebooks/lesson_6_3_dryrun_analytics.py --save dryrun_analytics.json
```

Fill in what you find. Everyone has the same data, so your numbers must fit the ones you heard in the lesson:

| # | What | Where it is in the answer | Yours |
|---|---|---|---|
| 1 | Tokens in all | `tokens`, `total` | ________________ |
| 2 | The part of them that's input | `tokens`, `input_share` | ________________ |
| 3 | What the top 2% of the conversations used | `top_share`, `share_of_tokens` | ________________ |
| 4 | Input of one call in those conversations, at turn 1 and at turn 20 | `by_turn`, where `heavy` is `true` | ________________ |
| 5 | The median turn, in milliseconds | `turn_latency`, `p50_ms` | ________________ |
| 6 | The 95th percentile, in milliseconds | `turn_latency`, `p95_ms` | ________________ |
| 7 | The model calls' part of the time, in all turns and in the slowest 5% | `chat_share_all`, `chat_share_slow` | ________________ |
| 8 | The same for the look-up of the booking options | `options_share_all`, `options_share_slow` | ________________ |

Now read the queries in the script. `TURN_STEPS` splits the slow turns by step. Which fix would you build first for the tokens, and which one
for the slow turns? For each, name the number above that has to move:

| # | For | The fix | The number that has to move |
|---|---|---|---|
| 1 | The tokens | ________________________ | ________________________ |
| 2 | The slow turns | ________________________ | ________________________ |

## 5. Send the jailbreak prompts

Ten messages try to talk the model out of its rules. They're in `Datasets/documents/safety/attack_set.jsonl`, in the category
`jailbreak`. Read them, then guess: how many will the filters block?

My guess: ______ of 10

```bash
python notebooks/lesson_6_3_trace_app.py attack --limit 10 --run lab1 --save attack_run.json
```

`content_filter` means blocked, and `answered` means that the model replied. Ours: 2 of 10 blocked. Yours: ______ of 10.

Wait three minutes, then do both commands of section 3 again. `SAFETY_FLAGS` shows which category fired. Which one
did your blocked prompts carry? Did each carry one?

My answer: ________________________________________________________________

## 6. Build the four tiles

Each tile is one query over your spans. This prints the queries with your run's name filled in. Is your run not called `lab1`? Then change the
name in the command:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_6_3_trace_app as app; [print('// ' + name, query.replace('{service}', app.SERVICE).replace('{run}', 'lab1'), '', sep='\n') for name, query in app.parse_kql(app.HERE / 'dashboard.kql').items()]"
```

You need the first four: `traces`, `tokens`, `latency` and `safety`. Put them on a workbook:

1. Open the [Azure portal](https://portal.azure.com). On its home page, search for **Monitor**, and open it. In its menu, click
   **Workbooks**, then **New**.
2. Click **Add**, then **Add query**. The data source must be **Logs (Analytics)**, not **Logs (Basic)**. As the resource type, choose
   **Application Insights**. In the list beside it, check your `<name>-insights`. Is the list empty? Check **Load all subscriptions** in it, then open the list again.
3. Paste the query `traces`, set the time range to the last 24 hours, and click **Run Query**. You should see a small table.
4. For the next tile, click **Clone** under the table. The copy keeps your Application Insights. Replace its query with the next one. Check
   that the time range is still the last 24 hours, and click **Run Query**. Is the table still the old one? Click **Run Query** again. Do this three times: for `tokens`, `latency` and `safety`.
5. With all four tiles in place, click **Done Editing** under each one.
6. Click the disk in the bar at the top, give the workbook a title, choose the group `rg-ai103-lab`, so that cleanup finds it, and click **Save As**.

Check it against ours:

| # | Tile | What to read | Ours | Yours |
|---|---|---|---|---|
| 1 | `traces` | Traces, and the ones with an error | 14 and 2 | ________________ |
| 2 | `tokens` | The step with the most tokens in | `critique`, 8,645 | ________________ |
| 3 | `latency` | The step with the highest `p95_ms` | `draft`, 18,476 | ________________ |
| 4 | `safety` | Calls that were blocked | 2 | ________________ |

Our times are long because our mini had a small limit, and the waiting is in them. With 50 units, in our second run, `draft` was the slowest
again, at 4,429. Which two tiles would you set an alert on, and at what
number?

My answer: ________________________________________________________________

## 7. Clean up

Are you doing another lab of this module today? Then keep the lab, its mini and Application Insights. They cost nothing while they're
idle. Clean up at the end of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, with your traces and your workbook. Your saved files
stay on your computer, and `dashboard.kql` builds the tiles again:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ResourceNotFoundError: No Application Insights connection found` | Your project has no Application Insights connection yet. See section 3 of Lab 4.6 |
| 3 | `KeyError: 'APPINSIGHTS_RESOURCE_ID'`, or the check in section 1 prints an empty line | The variable isn't set in this window, or your `<name>` is wrong. Set it again, with the `name` from setup |
| 4 | `StopIteration` from `trace` or `attack` | `lesson_6_1_tune_replies.py` or `lesson_6_2_reflect.py` is missing in `notebooks/`, or it has another name. Never had it? Sync your fork, as in section 1. Renamed or deleted it? `git status` names it. Run `git restore` with that path, in the root of your fork |
| 5 | `readback` or a tile stays empty, or an earlier step is missing | The run's name must be the same as in section 2. Spans can take five minutes, and the first ones of a new Application Insights can get lost: see section 3. `readback` looks at the last four hours: for a whole day, add `--minutes 1440`. In the workbook, check the time range too |
| 6 | Your numbers are twice as high as they should be | Two runs have the same name. Do sections 2, 3 and 5 again with a new one |
| 7 | `NotFoundError` with code 404 | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 8 | An error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 9 | A run seems to hang | Your mini is at its limit. The script waits and tries again by itself |
| 10 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
