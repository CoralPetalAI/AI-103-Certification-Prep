<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 5.6: The Agent Checkup

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 5.6

Trace one conversation and see where its seconds went. Let three evaluators score your agent, and question what they say. Then find out
what broke in Nexa Air's dry run, and what you'd fix first.

| # | Section | Lesson |
|---|---|---|
| 1 | [What it costs](#1-what-it-costs) | 5.6.4 |
| 2 | [Before you start](#2-before-you-start) | 1.4, 4.1, 4.6 |
| 3 | [Trace one conversation](#3-trace-one-conversation) | 5.6.3 |
| 4 | [Find it in the Foundry portal](#4-find-it-in-the-foundry-portal) | 5.6.3 |
| 5 | [Trace your Lesson 5.3 agent](#5-trace-your-lesson-53-agent) | 5.6.3 |
| 6 | [Run the three evaluators](#6-run-the-three-evaluators) | 5.6.4 |
| 7 | [Redo the error analysis](#7-redo-the-error-analysis) | 5.6.5 |
| 8 | [Clean up](#8-clean-up) | 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the tracing, the evaluators and the error analysis with these scripts on December 19 and 20, 2026, on a Mac, in a project of
> our own. On December 23, we ran the commands of sections 3, 5 and 6 once more, from a clean copy of these files. The steps in the portal
> weren't part of those runs. They follow Microsoft Learn, so what you see there may differ. We haven't run anything on Windows or Linux.

## 1. What it costs

| # | What | Price | When you pay |
|---|---|---|---|
| 1 | The mini, as your agent and as the judge | About 30 cents. In our run, seven cents went to the ten answers, and 23 cents to the two scorings | Each time you run section 6 |
| 2 | File search | About 3 cents: up to $2.75 for 1,000 searches, and ours did ten. The store is small enough to be free | For each search, in section 6 |
| 3 | Application Insights and its workspace | $0 for this lab | By the gigabyte of logs. The first 5 GB each month are free |

Section 7 needs no Azure at all. You can do it first, or alone.

## 2. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Three scripts in `notebooks/`: `lesson_5_6_trace_agent.py`, `lesson_5_6_evaluate_agent.py` and `lesson_5_6_error_analysis.py`. Not in your
  fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- The scripts of Labs 5.1, 5.2 and 5.3, in the same folder. The evaluation loads them, with the changes you've made.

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

Set the endpoint variable in this terminal window, with the `projectEndpoint` from setup. If you skipped setup, `az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your
`<name>`, and your endpoint is `https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`:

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

**The booking API.** Is one still running from Lab 5.5? It fails on purpose, so stop it with `Ctrl+C` in its window.

Open a **second terminal window** in the root of your fork, switch your environment on there too, and start the API:

```bash
python -m nexa_air_api
```

It prints nothing, and that's right: from now on, this window belongs to the API. `Ctrl+C` stops it. Leave it open, and do the rest of
the lab in your first window.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 5.6 - The Agent Checkup.md` in your fork.

## 3. Trace one conversation

This sends one traveler's message to a small agent that runs in the script, and turns tracing on first:

```bash
python notebooks/lesson_5_6_trace_agent.py run --save trace_run.json
```

It prints the ID of the trace, the message and the reply. Application Insights needs a few minutes to show the trace. Wait three, then ask
for its spans. The end of the command looks up the ID of your Application Insights:

```bash
python notebooks/lesson_5_6_trace_agent.py read --save trace_run.json --resource $(az monitor app-insights component show -g rg-ai103-lab -a <name>-insights --query id --output tsv)
```

No lines yet? Wait two more minutes, and run it again. Each line is one span: its milliseconds, its name, and for a model call or the
whole agent the tokens in and out. You can type into the fields of the PDF:

| # | What | Ours | Yours |
|---|---|---|---|
| 1 | Spans | 8 | ________________ |
| 2 | The whole chat, in milliseconds | 11,056 | ________________ |
| 3 | The two model calls, in milliseconds | 2,737 and 2,170 | ________________ |
| 4 | The look-up of the options, in milliseconds | 6,145 | ________________ |
| 5 | Tokens in, first and second model call | 290 and 516 | ________________ |

Our look-up was the first one since the API had started. Now do both commands once more. Which number changes the most, and why?

It's ____________________, because ________________________________________________.

The travelers' messages stay out of the trace, because of `enable_sensitive_data=False` in the script. Two details still get through.
The booking reference is in the name of our own first span, `traveler_chat A27XBX`. And look at the request to the booking API: your
terminal shows only its path, but the span holds the whole address, and that one ends with `?last_name=Wolf`. Together, they're what the
agent needs to look up a booking. What would you change before real travelers come?

I would ________________________________________________________________.

OpenTelemetry is an open standard for traces. Our script sets it up with a ready-made package, the Azure Monitor OpenTelemetry Distro, as
Agent Framework does. For a new app of your own, Microsoft recommends its newer
[Microsoft OpenTelemetry Distro](https://learn.microsoft.com/azure/azure-monitor/app/opentelemetry-enable). There, environment variables
decide how many traces are kept. This lab works as it is.

## 4. Find it in the Foundry portal

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. You're on its home page.
2. In the menu, click **Traces**. Does the page say "Create or connect an App Insights resource to enable tracing."? Then the connection
   from section 2 is missing: do section 3 of Lab 4.6. The page starts with the last day. Is your run older? Click **7D**, at the top
   right.
3. Copy the trace ID that the script printed into the page's search box. Then open the trace, to see its spans.

An empty list may only mean that it's too early. Refresh it after a few minutes. Still nothing? The agent of section 3 runs in your
script, and both kinds of traces land in Application Insights, so look there:

1. Open [portal.azure.com](https://portal.azure.com) and sign in with the same account. On its home page, click **Resource groups**,
   then `rg-ai103-lab`, then `<name>-insights`.
2. In its menu, under **Investigate**, click **Search**. Put in the trace ID, and open one of the results. The page that opens shows the
   whole trace.

What does the tree show you at a glance that the lines in your terminal don't? ________________________________________________

## 5. Trace your Lesson 5.3 agent

The agent you've just traced lives in your script. Your agent from Lab 5.3, `nexa-disruption-agent`, runs in Foundry, so the service
traces it, without a line of code from you.

It needs the policy store that you deleted at the end of Lab 5.3. Build it again:

```bash
python notebooks/lesson_5_2_policy_agent.py build-store --save store.json
```

This makes the version of Lab 5.3 once more, and asks it when Nexa Air 305 leaves Richmond:

```bash
python notebooks/lesson_5_3_tool_catalog.py local-time --store store.json --save local_time_run.json
```

Give it a few minutes. Then click **Traces** in the menu of the Foundry portal, and find a trace of `nexa-disruption-agent`. The service
writes one trace for each call to the model, so your one question made several. Open the trace, and copy the **Conversation ID** at the
top. Close it, and paste the ID into the search box over the list. Now you see all the traces of your question.

| # | What to check | The script's agent | Your Lesson 5.3 agent |
|---|---|---|---|
| 1 | How many model calls? | ________________ | ________________ |
| 2 | Which tools were called? | ________________ | ________________ |
| 3 | Which step was the slowest? | ________________ | ________________ |
| 4 | Can you read the traveler's words? | ________________ | ________________ |

## 6. Run the three evaluators

First the answers. This sends ten policy questions of the test set to the newest version of your agent, each in a new conversation, and
keeps every reply with its tool calls. It takes about five minutes:

```bash
python notebooks/lesson_5_6_evaluate_agent.py collect --limit 10 --save agent_eval.json
```

Then the scores. The evaluators run in Foundry, with your mini as the judge. That takes a few minutes more:

```bash
python notebooks/lesson_5_6_evaluate_agent.py evaluate --save agent_eval.json
```

Keep these first scores in a file of their own:

```bash
cp agent_eval.json agent_eval.names-only.json
```

Don't believe a score before you've read its reasons. This prints them for each verdict that failed:

```bash
python -c "import json; run = json.load(open('agent_eval.names-only.json', encoding='utf-8')); [print(f['case_id'], f['evaluator'], ':', f['reason'], '\n') for f in run['evaluation']['failures']]"
```

What do most of them complain about? ________________________________________________

### Read them in the portal

1. On the home page of your project, click **Evaluations**, then `lesson-5-6-agent-behavior`, then its run.
2. Compare the three scores with the ones in your terminal.
3. Below them, there's one line for each of the ten answers. Find one that failed, and read its reason beside it.

Later, after the second scoring, there are two evaluations with the same name. The newer one is the one with the passages.

### Is the judge right?

Take one failed case. Its reply and its citations are in `agent_eval.names-only.json`. The page behind `refund-policy-2026.md` is
`refund-policy-2026.html`, in `Datasets/documents/policy`, and the others work the same way. Open the page in your browser. Was the reply
wrong, or did the judge see too little?

Case ____________: ________________________________________________

Now show the judge what the search had found. The first command reads the passages back, without a model call. The second one scores the same
replies again:

```bash
python notebooks/lesson_5_6_evaluate_agent.py evidence --save agent_eval.json
python notebooks/lesson_5_6_evaluate_agent.py evaluate --save agent_eval.json
```

| # | Passed, out of ten | Ours, first | Yours, first | Ours, with the passages | Yours, with the passages |
|---|---|---|---|---|---|
| 1 | Intent resolution | 10 | ________ | 10 | ________ |
| 2 | Tool call accuracy | 10 | ________ | 10 | ________ |
| 3 | Task adherence | 2 | ________ | 10 | ________ |

Your numbers won't be exactly ours: the judge is a model too. If a small difference matters to you, copy the file and score the copy again
before you act on it. That's 9 to 15 cents each time.

Now delete the store. Yours is small enough to be free, but a big one costs money every day:

```bash
python notebooks/lesson_5_2_policy_agent.py delete-store --store store.json
```

## 7. Redo the error analysis

In March 2027, forty advisors tested the agent on 4,000 conversations, and 880 failed. Each failed one carries the advisor's note. Do this
part yourself before you run the script. These are the twenty different notes:

```bash
python -c "import sys; sys.path.insert(0, 'Nexa-Air-Data-Scripts'); from nexa.db import connect; [print(i, n) for i, (n,) in enumerate(connect().execute('''SELECT attributes['tester.note'] AS note FROM dryrun_traces WHERE parent_id IS NULL AND status = 'error' GROUP BY note ORDER BY md5(note)''').fetchall(), 1)]"
```

Sort them by their cause, not by their words. Ask of each note: what would I have to change, so that this doesn't happen again? Keep one group
for the rest:

| # | The cause | The numbers of its notes |
|---|---|---|
| 1 | ________________________________ | ________________________________ |
| 2 | ________________________________ | ________________________________ |
| 3 | ________________________________ | ________________________________ |
| 4 | The rest | ________________________________ |

Which group do you expect to be the biggest? ________________________________

Now the script. It sorts the notes too, and counts the conversations behind them:

```bash
python notebooks/lesson_5_6_error_analysis.py --save error_analysis.json
```

Compare. The script's sort is in `CATEGORIES`, at its top. Where did you decide differently, and would your group lead to another fix?

The difference: ________________________________________________________________

Then look at `trace_check`. For two categories it compares the notes with the traces: how many of the failed conversations lack the
tool, and how many of the good ones. Which of the two notes do the traces support better, and why?

They support ____________________, because ________________________________________________.

At last, the question that the VP Customer Service will ask you:

| # | Question | Your answer |
|---|---|---|
| 1 | What would you fix first? | ________________________________________________ |
| 2 | What exactly would you change: the code, the instructions, or a tool? | ________________________________________________ |
| 3 | How would you know that it worked? | ________________________________________________ |

## 8. Clean up

Did you stop halfway through section 6? Then delete the store first, with its last command. Stop the API with `Ctrl+C` in its window.

This is the last lab of the module, so clean up everything now. Cleanup deletes the whole group `rg-ai103-lab` without asking: your
agent and its conversations, the evaluation runs, Application Insights and its workspace. Your scripts and your saved files stay on your
computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` with `port=8050` in it | The booking API isn't running. Start it, as in section 2 |
| 3 | `No Application Insights connection string found`, and an `AttributeError` with `force_flush` at the end | Your project has no Application Insights connection. See section 2 |
| 4 | `argument --resource: expected one argument`, or `ValueError: No value for given attribute`, from `read` | The command got no resource ID. Check your `<name>`, and that `az` is signed in |
| 5 | `read` still prints nothing after ten minutes | Send the message again with `run`, and use the new trace. If you're not the owner of the subscription, you may also need the role **Log Analytics Reader** on your Application Insights |
| 6 | `NotFoundError` with code 404 that names a vector store | The store in `store.json` is deleted. Do section 5 again, both commands: the agent has to know the new store |
| 7 | `StopIteration` from `collect` | Your project has no version of the agent yet. Run both commands of section 5 |
| 8 | `FileNotFoundError` with `agent_eval.json`, or `KeyError: 'evaluation'` | A step is missing. The order is `collect`, `evaluate`, `cp`, then `evidence` and `evaluate` |
| 9 | Fewer than ten under `scored` | The judge hit the limit of your mini, and a verdict came back empty. Run `evaluate` again after a minute |
| 10 | An error with code 404, 401 or 403 | Your mini or your role is only minutes old. Wait up to ten minutes, even if the deployment said `Succeeded`, and try again. Still 404? Check that the deployment is called `gpt-5.4-mini` |
| 11 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 12 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |
| 13 | `RuntimeError: evaluation run ended failed`, for example with `Timeout` | The service didn't finish the scoring. Your answers are saved: run `evaluate` again. Ours worked the second time |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
