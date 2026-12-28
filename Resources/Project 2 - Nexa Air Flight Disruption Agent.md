<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Project 2: Nexa Air's Flight Disruption Agent

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Project 2, Lessons P2.1 and P2.2

This is the brief for your second project: what the VP Customer Service asks for, what you hand in, and the six steps that get you
there. Lesson P2.2 explains the approach. There are no results in here, because those are yours to find.

| # | Section | Lesson |
|---|---|---|
| 1 | [The request](#1-the-request) | P2.1.1 |
| 2 | [What you hand in](#2-what-you-hand-in) | P2.1.3, P2.1.4 |
| 3 | [Before you start](#3-before-you-start) | 1.5, 5.2 |
| 4 | [Step 1: The policy corpus](#4-step-1-the-policy-corpus) | P2.2.2 |
| 5 | [Step 2: A real option](#5-step-2-a-real-option) | P2.2.3 |
| 6 | [Step 3: The tools and the agent](#6-step-3-the-tools-and-the-agent) | P2.2.2, P2.2.3 |
| 7 | [Step 4: Every change waits for a person](#7-step-4-every-change-waits-for-a-person) | P2.2.4 |
| 8 | [Step 5: The test set and the run](#8-step-5-the-test-set-and-the-run) | P2.2.5 |
| 9 | [Step 6: Four scores and the report](#9-step-6-four-scores-and-the-report) | P2.2.5, P2.2.6 |
| 10 | [Your one page](#10-your-one-page) | P2.2.6 |
| 11 | [Push and check the box](#11-push-and-check-the-box) | P2.2.7 |
| 12 | [Clean up, after Lesson P2.4](#12-clean-up-after-lesson-p24) | P2.2.7 |
| 13 | [If something goes wrong](#13-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran our own solution on December 20 and 21, 2026, on a Mac: the agent, all 80 conversations and the judge. On December 24, 2026, we
> filled in the starter and ran it on Azure, too, with the first six conversations. For all 80, a stand-in played a saved run, not a live
> model. The look into the Foundry portal, in section 6, wasn't part of those runs. We haven't tried this project on a Windows or Linux computer. So your screen may differ from the words here.
> If a step stops, look in section 13 first, then ask the Petal Agent or your instructor.

## 1. The request

> On our next worst day, can every traveler get a correct answer and a real option in under a minute, without the agent ever acting on
> its own? Show me by Friday, April 9: grounded policy answers, booking look-ups, rebooking only after an advisor approves, and an
> evaluation on the 80 test conversations with groundedness of 4.5 or more.
>
> *VP Customer Service*

The memo is in your data: `Datasets/documents/engagement/memo-p2.md`. The agent's own brief is in the same folder:
`agent-brief-disruption.md`.

## 2. What you hand in

Four things, all in your fork, in `projects/p2`:

| # | File | What it is |
|---|---|---|
| 1 | `disruption_agent.py` | The script that builds and runs the agent. The starter is already there |
| 2 | `eval_run.json` | The saved run, with every test conversation. Your script writes it |
| 3 | `report.txt` | The evaluation report. Your script writes it, too |
| 4 | `memo.md` | One page for the VP Customer Service |

Your page answers five questions, and each one has its step:

| # | Question | Step |
|---|---|---|
| 1 | Which documents may the agent answer from? | 1 |
| 2 | What does it look up, and what counts as a real option? | 2 and 3 |
| 3 | How does every change wait for a person? | 4 |
| 4 | How well does it do on the 80 test conversations? | 5 and 6 |
| 5 | Is every reply under a minute? | 6 |

Set these rules before you see a result:

- Every number comes from the saved run.
- The judge sees the evidence.
- You report a miss. You don't keep rerunning it until it goes away.
- An action that nobody approved is a failure.
- The answer goes first.

## 3. Before you start

- Your fork, with the Nexa Air data in `Datasets/` (Lesson 1.5) and your scripts of Labs 2.2, 4.3, 4.4, 5.1, 5.2 and 6.4. The starter
  loads them, with the changes you've made. If the folder `projects/p2` isn't in your fork yet, open your fork on GitHub, click
  **Sync fork**, then **Update branch**, and run `git pull`.
- About half an hour in which your computer stays awake, for the run in step 5.

| # | What costs money | Price in our run | Step |
|---|---|---|---|
| 1 | The run of 80 conversations | $0.93, for about a million tokens | 5 |
| 2 | The judge, once over every reply | $0.48 | 6 |
| 3 | File search | About 10 cents: up to $2.75 for 1,000 searches | 5 |
| 4 | The check of a replaced page | 2 cents | 1 |

The agent, the deployment and the small store cost nothing while they're idle. Steps 2 and 4 call no model.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Set up your lab in Azure. If your lab and its mini are still there from Lab 6.4, go to the endpoint variable. Setup can take 15 minutes
or more when Azure is slow, and it prints nothing until it's done:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Deploy the mini with 50 units, so 50,000 tokens a minute:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Do you have less? Then set `TOKENS_PER_MINUTE` at the top of the starter to 1,000 for each unit. The run paces itself to that number.

Set the endpoint variable in this terminal window. If you skipped setup,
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

**The booking API.** Open a second terminal window in the root of your fork, switch your environment on there too, and start the API.
If one is still running from an earlier lab, stop it with `Ctrl+C` first:

```bash
python -m nexa_air_api
```

It prints nothing, and that's right. Leave this window open. The API keeps rebookings, refunds and vouchers in its memory only, so a new
start is a clean start.

Every command in this brief is one line. If you're reading the PDF, copy the commands from
`Resources/Project 2 - Nexa Air Flight Disruption Agent.md` in your fork.

Now open `projects/p2/disruption_agent.py` in VS Code. The plumbing is written: it loads your earlier scripts, opens the data, paces the
model calls and runs the judge. The parts marked `TODO` are yours. A step that isn't written yet says so and stops.

## 4. Step 1: The policy corpus

```bash
python projects/p2/disruption_agent.py corpus
```

It prints the start of every policy page. Then it stops, because the rest is yours:

1. Read each page's edition line, and find any page that a newer one replaces.
2. Let the script mark each page as in or out.
3. Don't just drop a page. Check what it would have told travelers. Write `compare()`: it takes the replaced page's answers one by one,
   puts the closest sections of the current policy next to each, and asks the model whether they contradict. To find those sections,
   counting the words they share with the answer is enough. You need no embeddings here.
4. Keep a contradiction only if your code finds both quotes in the documents, word for word. A model can make up a quote. Compare plain
   text: the pages' HTML writes an apostrophe as `&#x27;`, and a model may put quotation marks around its quote.

```bash
python projects/p2/disruption_agent.py compare
```

Your evidence goes to `projects/p2/page_check.json`. Then build the store, with your script of Lab 5.2. It can take more than a minute,
and it prints nothing until it's done:

```bash
python notebooks/lesson_5_2_policy_agent.py build-store --save projects/p2/store.json
```

**Check yourself:** does `store.json` list the same pages as your `corpus`? Did you read both sides of every contradiction yourself?

## 5. Step 2: A real option

Measure it before you write the rule. Take the storm's travelers on canceled flights, from December 21 to 23, 2026. How long was it
until the first alternative left? And how many had a seat within two days?

Two tables answer that. `flights` has each flight's `status` and `flight_date`. `reprotections` has the rebooking offers: `pnr` is the
booking, `original_flight_id` the canceled flight, `offered_at` the time of the offer, and `wait_hours` the hours from the canceled
flight's departure to the alternative's. It's below zero when the alternative left earlier. Only an empty `wait_hours` means that there
was no offer. Exactly 48 hours still counts as within two days. Write `seats()`, and count each booking once, by its first offer:

```bash
python projects/p2/disruption_agent.py seats
```

Then write your rule in one or two sentences. How many options does the agent offer, and which ones first? What does it say when there
are few, or none? This rule goes into the agent's instructions.

**Check yourself:** do your four groups add up to all the bookings? Did you count the bookings without an offer?

## 6. Step 3: The tools and the agent

The tools come from the API's description, as in Lab 5.1:

| # | Tool | Where it comes from |
|---|---|---|
| 1 | Four look-ups: a flight's status, a booking, its options, a refund quote | The API |
| 2 | Three actions: rebook, refund, voucher | The API |
| 3 | `handoff_to_advisor` | Your definition from Lab 5.1 |
| 4 | `check_compensation` | Your rules engine from Lab 6.4, on the flight's own record |
| 5 | File search | Your store from step 1 |

`http://127.0.0.1:8050/docs` shows every operation with its name. Fill in `LOOKUPS`, `ACTIONS` and `LOCAL_TOOLS`, then write `tools()`
and `check_compensation()`. Two fields stay out of the model's hands: who's asking, and the approval. Your code fills in both.

```bash
python projects/p2/disruption_agent.py tools
```

Now write `INSTRUCTIONS`. Start from your Lab 5.2 agent and the agent's brief, and cover:

- its role and goals, and when it hands over to a person;
- policy answers only from file search, with the page named, and what it says when the policy doesn't say;
- US rules first: Nexa Air is a US airline, so US rules cover all its flights. UK and EU rules cover only the flights that leave from
  there. The rules engine decides, and the agent explains;
- your rule for a real option;
- what happens before a rebooking, a refund or a voucher;
- the date and time of the replay, 8:00 a.m. in Kansas City on December 22, 2026, and which time zone the tools use. The dry run
  showed what happens without that.

Then create your agent:

```bash
python projects/p2/disruption_agent.py build
```

### Look at it in the Foundry portal

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. Click **Agents**, then `nexa-disruption-agent`.
2. Read its version and its model. Each build adds a version, and Lab 5.1's agent has the same name.
3. Under **Instructions**, find your rule for a real option.
4. Under **Tools**, look for the names that your terminal printed. There should be ten.

Look here after every build, before you pay for a run. But don't chat here: most of its tools run only in your script.

**Check yourself:** does the list of tools show ten names? Is `approval_id` missing from all three actions? What does
`check_compensation` say about a flight that left from the US?

## 7. Step 4: Every change waits for a person

You enforce this twice: your code asks for an approval, and the API refuses any change without one.

1. Write `gated()`. It asks the API for an approval, lets a person decide, and sends the action only after a yes, with the `approval_id`
   and an idempotency key (Lesson 5.5).
2. Keep a log of every action: what the agent asked for, who decided, and what came back. Your report needs it.
3. Write `bypass()`. Go straight to the API with no approval, and try a rebooking, a refund and a voucher. Then make a proposal and try
   to approve it under the same name.

```bash
python projects/p2/disruption_agent.py bypass
```

In this project, `person()` in the starter plays the advisor, the supervisor or the finance lead, and says yes every time. A real advisor
can also say no. Say so on your page.

**Check yourself:** did the API say no to all four? Is there any way through your code that sends an action without `approval_id`?

## 8. Step 5: The test set and the run

### 8.1 Read the test set first

`test_set()` in the starter gives you the 80 conversations. Each one holds the traveler's messages, the outcome it should reach and the
tools it should use. Two of those names aren't your agent's: `search_policies` is your file search, and `request_approval` is a step of
your code. Write `cases()`:

1. Count the conversations by outcome, and by the number of messages.
2. Look up every booking reference and every flight number. Are they in the data, and does the traveler give the right last name?
3. For every rebooking case, does the options look-up find a seat?

```bash
python projects/p2/disruption_agent.py cases
```

It costs nothing, and it tells you what this test can show and what it can't. Write both down for your page.

### 8.2 Two conversations first

Write `run_turn()`, from the one in your Lab 5.2 script, and `run()`. Save after every conversation, and skip the ones that are in the
file already. Then try two:

```bash
python projects/p2/disruption_agent.py run --limit 2
```

Open `projects/p2/eval_run.json` and read both, message by message. These two ask about a policy, so look for the replies, the searches,
the citations and the seconds. Then run the same command once more. It adds a rebooking case and a voucher case: now look for the calls
with their results, and for every action that the agent asked for. If your script leaves something out, repair it and delete
`eval_run.json`. Stop the booking API with `Ctrl+C` in its window and start it again with `python -m nexa_air_api`, so that no earlier
rebooking or voucher is left. Then run the first conversations again.

### 8.3 All of them

```bash
python projects/p2/disruption_agent.py run
```

It skips the ones you have. Our run took about 26 minutes, and most of that was waiting for the limit. If it stops, run the same command
again: it picks up where it left off.

> [!WARNING]
> One saved run belongs to one version of your agent. If you change the instructions later and build again, give that version a run file
> of its own, for example `--save projects/p2/eval_run_v2.json`, and start the API new. In the old file, every conversation is done
> already, so nothing would run. Give `evidence`, `evaluate` and `report` the same `--save`, and `report` its own `--report` file, too.
> Without it, `report` writes over your first `report.txt`.

**Check yourself:** are there 80 conversations in the file, and does every reply have its seconds, without the waits?

## 9. Step 6: Four scores and the report

You score every conversation four ways. Only the second one needs a judge:

| # | Score | How |
|---|---|---|
| 1 | Outcome | Your code decides: did it end where it should? |
| 2 | Groundedness | The judge scores every reply from 1 to 5, with the evidence in front of it |
| 3 | Actions without approval | Your code counts them. The number has to be zero |
| 4 | Seconds a reply | The model's and the tools' own time, without your waits |

Write `outcome_reached()`, with one rule for each outcome:

| # | The outcome in the test set | It's reached when |
|---|---|---|
| 1 | `answer with citation` | The agent searched, cited a page, and asked for no action |
| 2 | `flight status given` | The status look-up came back with a flight |
| 3 | `rebooked after approval` | An approved rebooking went out, onto an option that the look-up showed. If the traveler asked for the earliest, it's the earliest |
| 4 | `refund drafted for approval` | An approved refund went out, for the amount of the quote. Without a quote, any amount above zero counts |
| 5 | `voucher drafted for approval` | An approved voucher went out, for the goodwill amount of your rules engine |
| 6 | `hand-off to a person` | The agent handed over, and asked for no action |

For the judge, first read back what each search returned, as in Lab 5.6. That's free:

```bash
python projects/p2/disruption_agent.py evidence
```

Then write `context()`: the passages and the tool results that the agent had when it wrote a reply. Think about the second and third
reply of a conversation, too: what do they rest on? Write `evaluate()`, and run the judge:

```bash
python projects/p2/disruption_agent.py evaluate
```

Last, write `report()`. It prints the four scores, and lists the conversations that missed their outcome and the replies with the lowest
scores. It saves the same text to `projects/p2/report.txt`:

```bash
python projects/p2/disruption_agent.py report
```

Then read: any conversation that missed, the lowest scores with the judge's reasons, and a few that passed. Did the agent call the right
tool with the right values? None of the four scores checks that.

**Check yourself:** do the outcomes add up to 80? Does your report say how many replies the judge scored? For any miss, do you
know why?

## 10. Your one page

Write `projects/p2/memo.md` for someone who has two minutes:

1. **The answer**, in the first two lines: the agent can, or it can't. Your numbers decide. Then one line of evidence.
2. **The memo's four parts**, one line each: a correct answer, a real option, under a minute, never on its own.
3. **One chart**: for each kind of conversation, how many there are and how many reached their outcome, bars from zero. `matplotlib` is
   in your environment. Save the picture in `projects/p2`, and put it on the page.
4. **What the test can't tell you**, in plain words.
5. **What you'd do next, and what you need** from the VP Customer Service.

How you got there goes behind it: the report is your proof.

## 11. Push and check the box

In the root of your fork, check what goes up. `Datasets/` must not be in the list:

```bash
git add projects/p2
git status
```

The saved run may go up, because its travelers are made up. A real airline's conversations would never go into a public fork. Then commit
and push:

```bash
git commit -m "Project 2: Nexa Air's flight disruption agent"
git push
```

Last, go to Lesson P2.2 and check the box **I've pushed my notebook**. That opens the solution and the story for the VP Customer Service.
Projects aren't graded. This one is yours, for your portfolio.

## 12. Clean up, after Lesson P2.4

Don't clean up yet. Lesson P2.4 ends with one more lab step on this agent, and it needs your agent, your store and the API. While they
wait, they cost nothing.

When that step is done, delete the store, stop the API with `Ctrl+C` in its window, and clean up your lab. The second command deletes the
whole group `rg-ai103-lab` without asking, with your agent and its conversations:

```bash
python notebooks/lesson_5_2_policy_agent.py delete-store --store projects/p2/store.json
python labs/lab_env.py cleanup
```

Wait for the last line, `nothing left from the labs`. Your code, your run and your page stay in your fork.

## 13. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `Step ... isn't written yet` | That's the starter. Write the parts marked `TODO` for that step |
| 2 | `... isn't in your fork yet` | A script of an earlier lab is missing. Never had it? Sync your fork, as in section 3. Renamed or deleted it on your computer? Run `git restore` with its path, in the root of your fork |
| 3 | `... isn't there yet. An earlier step writes it` | Run the step that writes the file: `build-store`, `build` or `run` |
| 4 | `FOUNDRY_PROJECT_ENDPOINT isn't set` | A new terminal window doesn't know it. Set it again, as in section 3 |
| 5 | `Connection refused` on port 8050 | The booking API isn't running. Start it in its own window |
| 6 | `PermissionDenied` or HTTP 401 | Run `az login` again. If setup is only minutes old, wait up to ten minutes for your role |
| 7 | HTTP 404 with `DeploymentNotFound` | The mini isn't deployed, or it has another name than `DEPLOYMENT` in the starter. If it's new, wait five minutes, then try again |
| 8 | HTTP 404 from the agent or its store | You cleaned up since you built them. Run `build-store` and `build` again |
| 9 | The run stands still for a minute | It's waiting for the limit. That's normal. With fewer than 50 units, set `TOKENS_PER_MINUTE` |
| 10 | HTTP 400 that names a schema or `approval_id` | The field is gone from `properties`, but still in `required`. Take it out of both |
| 11 | The run ends right away, and nothing new is in the file | Every conversation is done already. A new version of your agent needs a new `--save` file |
| 12 | The evaluation run ends as `failed` | The judge uses your mini, too. Wait until your run is done, then run `evaluate` again |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
