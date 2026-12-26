<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 10.1: The Throttled Afternoon

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 10.1

The CISO wants to know what happens when it gets busy, and what the agent will cost. Measure one stormy afternoon in the pilot's call log,
throttle your own deployment on purpose, and put a price on a thousand conversations. Then set up the brake that your budget doesn't have.
This lab costs less than a cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Measure the pilot's throttling and its tokens](#2-measure-the-pilots-throttling-and-its-tokens) | 10.1.3, 10.1.4, 10.1.7 |
| 3 | [Provoke a 429, and read its headers](#3-provoke-a-429-and-read-its-headers) | 10.1.4 |
| 4 | [Retry it, with backoff](#4-retry-it-with-backoff) | 10.1.5, 10.1.6 |
| 5 | [Price a thousand conversations](#5-price-a-thousand-conversations) | 10.1.7 |
| 6 | [Open cost analysis, and set your first cost control](#6-open-cost-analysis-and-set-your-first-cost-control) | 10.1.8 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We sent the bursts of sections 3 and 4 on December 21, 2026, on a Mac, to a deployment of our own with 50 units, as in this lab. The numbers under
> "ours" come from those runs. On December 24, we ran the commands of sections 3, 4 and 6 again, as they stand here. The portal steps come from
> Microsoft's pages, and we haven't tried anything here on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Three new scripts in `notebooks/`: `lesson_10_1_pilot_calls.py`, `lesson_10_1_throttle_demo.py` and `lesson_10_1_cost_control.py`. Not in
  your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- About an hour. Section 2 needs no Azure, so you can do it in a second terminal window while setup runs, with your environment on there, too.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Set up your lab in Azure. Is it still there from an earlier lab? Then keep it, and go on with the mini. Setup can take 15 minutes or more
when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`, and gives you the **Foundry User** role, which can take up to ten minutes to work. If you skipped
setup, `az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your `<name>`, and your endpoint is
`https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`.

Deploy the mini, if you don't have it from an earlier lab. The last number is what this lab is about, its capacity in units:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show --deployment-name gpt-5.4-mini -g rg-ai103-lab -n <name> --query properties.provisioningState --output tsv`.

**What it costs, before your first paid call.** These are the prices for East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 24, 2026:

| # | What you pay for | US dollars | This lab |
|---|---|---|---|
| 1 | The mini, input and output | 0.825 and 4.95 for a million tokens | Less than a cent. All our bursts together used 4,000 tokens |
| 2 | The cost control, in preview | We found no price for it, on that list or on Microsoft's pages | Nothing that we know of |

Nothing in this lab costs money while it's idle. Every command is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 10.1 - The Throttled Afternoon.md` in your fork.

## 2. Measure the pilot's throttling and its tokens

This section only reads the generated data, so everybody gets the same numbers. Look at the log first, then count the throttled calls by day:

```bash
python notebooks/lesson_10_1_pilot_calls.py load
python notebooks/lesson_10_1_pilot_calls.py by_day
```

Which day stands out? Its hours come next, in US Central time, and then its minutes:

```bash
python notebooks/lesson_10_1_pilot_calls.py peak_hours
python notebooks/lesson_10_1_pilot_calls.py per_minute
```

| # | What to read | Yours |
|---|---|---|
| 1 | The day, and its throttled calls | ________________________________ |
| 2 | The hours in which every one of them falls | ________________________________ |
| 3 | The share of calls throttled in those hours, and on every other day | ________________________________ |
| 4 | The chat deployment: its busiest minute that afternoon, and on any other day | ________________________________ |
| 5 | Its throttled share in the busier half of the minutes, and in the quieter half | ________________________________ |

Look at the last row again. If short bursts were the cause, which half would you expect to be throttled more? And what does the log leave out
that you'd need to be sure?

My answer: ________________________________________________________________

Now the tokens. How many model calls did your blueprint of Project 1 plan for each conversation, and how many did the pilot make? The blueprint's
numbers in this lab are ours. Yours can differ, because its tokens came from your own probe:

```bash
python notebooks/lesson_10_1_pilot_calls.py per_conversation
```

| # | For each conversation | The blueprint | The pilot |
|---|---|---|---|
| 1 | Model calls | 3 | ________ |
| 2 | Tokens, in and out together | 2,646 | ________ |
| 3 | Tokens in | See your own | ________ |
| 4 | Tokens out | See your own | ________ |

Keep the last two rows. You need them in section 5.

## 3. Provoke a 429, and read its headers

Set the endpoint variable in this terminal window, with your `projectEndpoint`:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
```

Read `burst` and `headers` in `notebooks/lesson_10_1_throttle_demo.py`. The script sends short requests, fifteen at a time, and stops soon after the
third 429. Your deployment has 50 units. How many requests a minute is that, and how many will be answered before the first 429?

My guess: ________________________________________________________________

```bash
python notebooks/lesson_10_1_throttle_demo.py headers --save throttle_run.json
```

It prints the count, the headers of an answered call, and the headers of a throttled one:

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | Sent, answered, throttled | 71, 56 and 15 | ________________ |
| 2 | `x-ratelimit-limit-requests` | 50 | ________________ |
| 3 | `x-ratelimit-limit-tokens` | 50000 | ________________ |
| 4 | `x-ratelimit-remaining-requests`, in the answered call | 38 | ________________ |
| 5 | `retry-after-ms`, in the throttled call | 3256 | ________________ |

Your counts will differ from ours: it depends on how fast your requests arrive. Which of the two limits did you hit, requests or tokens? How can
you tell from the headers?

My answer: ________________________________________________________________

## 4. Retry it, with backoff

Read `backoff` in the script. Where does it wait as long as the service asks, and what does it do if the service doesn't say?

Now keep the pressure on. The first command uses up your minute's requests again. Then sixty requests go through a client with its default settings,
and sixty more through `backoff`. Paste all three lines at once, so that your limit gets no rest in between. Together they take about two minutes:

```bash
python notebooks/lesson_10_1_throttle_demo.py headers --save throttle_run.json
python notebooks/lesson_10_1_throttle_demo.py client --burst 60 --save throttle_run.json
python notebooks/lesson_10_1_throttle_demo.py backoff --burst 60 --save throttle_run.json
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | Default client: answered, of 60 | 39 | ________________ |
| 2 | Default client: retries that the library took | 70 | ________________ |
| 3 | Backoff: answered, of 60 | 51 | ________________ |
| 4 | Backoff: attempts in all | 171 | ________________ |

In our backoff run, 7 requests gave up, and 2 more lost their connection. On December 24, the default client got 35 answers after 79 retries, and backoff
got 53 with 201 attempts. With a minute's rest before each burst, all sixty got through, both times. Which of the two clients would you use for a traveler who is waiting? And
what do both of them still not give you?

My answer: ________________________________________________________________

### The quota behind it

1. On the home page of your project in the [Foundry portal](https://ai.azure.com), click **Manage**, then **Quota**. Stay on the tab **Token per
   minute**.
2. Find the line of your mini with **Data Zone Standard**, the type you deployed. How much is in use, and what's the limit? ________ of ________
3. Click the line. Which deployments share this quota? ________________________________
4. Find the pencil beside your deployment, and don't click it. With it, you could move quota over. If a second deployment stood there idle, which
   of the two would you change first? ________________

## 5. Price a thousand conversations

Do it by hand first. Take the tokens in and out from section 2, and the prices of the mini from section 1. Work out one conversation, then a
thousand:

My calculation: ________________________________________________________________

Now compare. The second command puts the pilot's cost into a whole month of the full US rollout, with the search service, against the CTO's cap:

```bash
python notebooks/lesson_10_1_pilot_calls.py cost
python notebooks/lesson_10_1_pilot_calls.py rollout
```

| # | What to read | The blueprint | The pilot |
|---|---|---|---|
| 1 | A thousand conversations | $2.72 | ________________ |
| 2 | The busiest month at full rollout, and its share of the $30,000 cap | See your own | ________________ |

The log names deployments, not models, so the script prices both as the mini. What if the chat deployment ran the large model, gpt-5.4? This changes
nothing in the file:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_10_1_pilot_calls as p; p.show('rollout', p.rollout(p.con(), {**p.DEPLOYMENT_MODEL, 'nexa-chat-dzus': 'gpt-5.4'}))"
```

Does the cap still hold? And where would you save first: with a smaller model, or with fewer calls in each conversation?

My answer: ________________________________________________________________

## 6. Open cost analysis, and set your first cost control

**First, the bill.** Your bursts aren't on it yet. Costs show up hours after use, and on pay-as-you-go, it can take up to three days. Your older
labs are there:

1. Sign in to the [Azure portal](https://portal.azure.com), and search for **Cost Management**. Open **Cost analysis**, and check that the scope at the top is
   your subscription.
2. Open a view that you can change, such as **Accumulated costs**.
3. Set **Group by** to **Meter**. Then group by **Resource**.
4. Add a filter on the resource group `rg-ai103-lab`. Groups that you've cleaned up still count.

A new subscription can take 48 hours to show anything.

| # | What to read, for this month | Yours |
|---|---|---|
| 1 | The total | ________________ |
| 2 | The biggest meter, and which lab it came from | ________________________________ |

**Then the brake.** Your budget from Lesson 1.4 sends emails. A cost control stops the requests. Read `cost_control` in
`notebooks/lesson_10_1_cost_control.py`: where are the amount, the reset and the action? Tell the script which resource to use:

**Windows**

```powershell
$env:AZ_RG = "rg-ai103-lab"
$env:AZ_FOUNDRY = "<name>"
```

**Mac and Linux**

```bash
export AZ_RG="rg-ai103-lab"
export AZ_FOUNDRY="<name>"
```

This blocks all model requests on your Foundry resource once they've cost $5 in a month. Then it reads the control back:

```bash
python notebooks/lesson_10_1_cost_control.py create --amount 5
python notebooks/lesson_10_1_cost_control.py show
```

You should see `created monthly-5-block: it counts within 15 minutes`, and then `monthly-5-block: $5 Monthly, Block at 100%`.

Find it in the portal, too. Open [Microsoft Foundry](https://ai.azure.com), select **Manage**, then **Cost**, then the **Cost Control** tab, and choose your subscription
and your resource. It may say that the usage is unavailable: to show that, Foundry needs Application Insights. The block works without it. We tried that on December 24, with a control of one cent. What we spent in its first minute didn't stop us.
What we spent 16 minutes later did.

Look at your bill again. Would $5 have stopped you in the middle of a lab this month? Which amount and which reset would you choose for yourself?

My answer: ________________________________________________________________

## 7. Clean up

**Are you going on with Module 10 in the next days?** Then keep your lab. Cleanup also deletes the storage container from Lab 9.1, and Lab 10.3
needs it. Nothing here costs money while it's idle. Only the cost control has to go, or it may stop you in a later lab:

```bash
python notebooks/lesson_10_1_cost_control.py delete --name monthly-5-block
python notebooks/lesson_10_1_cost_control.py show
```

The last line should say `no cost control on this resource`. Do you want a brake that stays? Then create one with an amount that fits all your labs.

**Otherwise clean up now.** Cleanup deletes the whole group `rg-ai103-lab` without asking, and the cost control goes with it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, or a sign-in error | See rows 1, 2 and 4 of section 8 in Lab 4.1 |
| 2 | `Set FOUNDRY_PROJECT_ENDPOINT (Lesson 4.1).` or `set AZ_RG and AZ_FOUNDRY first` | The variables live in one terminal window. Set them again in this one, with section 3 or section 6 |
| 3 | `the service answered [404]: check --deployment` | There's no deployment called `gpt-5.4-mini`, or it's new. Deploy it with section 1, and wait five minutes |
| 4 | `the service answered [401]` or `[403]` | Your role isn't active yet. Wait up to ten minutes after setup has given it to you, then run the command again |
| 5 | No 429 at all, and `a throttled call: null` | Your requests arrived too slowly for your limit. Run it again with `--burst 240`, or look at `x-ratelimit-limit-requests`: does your deployment have more than 50 units? |
| 6 | The deployment fails with `InsufficientQuota`, or with a message about the model's version | See rows 1 to 3 of section 7 in Lab 2.2. With fewer units, your limits are lower, and you see a 429 sooner |
| 7 | `monthly-5-block already exists on this resource` | You have it already. Go on with `show`, or delete it first |
| 8 | `Your Foundry resource is still changing` | Wait a few minutes, then run the same command again |
| 9 | `Azure refused the control` | You used `--track-only`. That needs Application Insights, and the message says where to connect it |
| 10 | Every model call stops with a 429 for hours | Have you spent the amount of your cost control? Delete the control, and wait up to 15 minutes. Ours let us in again after two |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
