<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 10.2: Drift or Noise

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 10.2

The pilot ran for four weeks. Did it stay as fast, as safe and as well grounded as on day one? Draw the charts, find the topic that moved, and
see what a touchier rule would have told you. Then make a real alert that emails you. This lab costs nothing, if you delete the alert today.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Chart latency with its tokens, and safety events as a rate](#2-chart-latency-with-its-tokens-and-safety-events-as-a-rate) | 10.2.3, 10.2.6 |
| 3 | [Find the drifting topic](#3-find-the-drifting-topic) | 10.2.4, 10.2.5 |
| 4 | [Try a touchier rule](#4-try-a-touchier-rule) | 10.2.5, 10.2.7 |
| 5 | [Make an alert that emails you](#5-make-an-alert-that-emails-you) | 10.2.3, 10.2.7 |
| 6 | [Clean up](#6-clean-up) | 1.4.8 |
| 7 | [If something goes wrong](#7-if-something-goes-wrong) | Any time |

> [!NOTE]
> We made, read and deleted the same action group and the same alert on December 23, 2026, on a Mac, with a throwaway resource of our own. On
> December 26, we made them again on our lab resource, with a real email address, and let the alert ring: the emails in section 5 are the ones we got.
> Azure knew that address already, so we haven't seen the passcode ourselves: that part comes from Microsoft's pages. We haven't tried anything here on
> Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Two new scripts in `notebooks/`: `lesson_10_2_pilot_monitor.py` and `lesson_10_2_alerts.py`. Not in your fork yet? Open your fork on GitHub, click
  **Sync fork**, then **Update branch**, and run `git pull`.
- About 45 minutes. Sections 2 to 4 need no Azure. Everybody gets the same numbers there.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Section 5 needs your lab in Azure. If yours is gone, set it up now, and do sections 2 to 4 in a second terminal window meanwhile, with your
environment on there, too. Setup can take 15 minutes or more when Azure is slow. This lab needs no model:

```bash
az login
python labs/lab_env.py setup
```

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 10.2 - Drift or Noise.md` in your fork.

> [!TIP]
> The video also shows `lesson_10_2_continuous_eval.py`, the rule that we put on our own agent. It's in `notebooks/` if you want to read it. This lab
> doesn't run it.

## 2. Chart latency with its tokens, and safety events as a rate

First the numbers: the whole month, and the lowest and highest of its days:

```bash
python notebooks/lesson_10_2_pilot_monitor.py latency
python notebooks/lesson_10_2_pilot_monitor.py safety_rate
```

Now the charts. Save this as `notebooks/my_pilot_charts.py`:

```python
"""The pilot day by day: latency with its tokens, and safety events as a rate."""
import matplotlib
matplotlib.use("Agg")                       # draw into a file, without a window
import matplotlib.pyplot as plt
import lesson_10_2_pilot_monitor as pm

c = pm.con()
chat = [d for d in pm.latency(c)["by_day"] if d["deployment"] == "nexa-chat-dzus"]
rate = pm.safety_rate(c)
days = [d["day"][8:] for d in chat]         # the day of May

fig, (a, b, e) = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
a.plot(days, [d["p95_ms"] for d in chat])
a.set(title="95th percentile latency, in milliseconds", ylim=(0, 2400))
b.plot(days, [d["tokens_out"] for d in chat])
b.set(title="Tokens generated per call", ylim=(0, 120))
e.plot(days, [d["per_1000"] for d in rate["by_day"]])
e.axhline(rate["band_high"], linestyle="--")
e.set(title="Safety events per 1,000 calls. Dashed: the top of the band", ylim=(0, 12))
e.set_xlabel("Day of May 2027")
fig.tight_layout()
fig.savefig("my_pilot_charts.png")
print("saved my_pilot_charts.png")
```

```bash
python notebooks/my_pilot_charts.py
```

Open `my_pilot_charts.png` in the root of your fork, and read the three charts from top to bottom. The first two show the chat deployment, the third all calls:

| # | What to look for | Yours |
|---|---|---|
| 1 | Did the calls get slower during the month? | ________________________________ |
| 2 | Did the answers get longer? | ________________________________ |
| 3 | The day with the highest rate of safety events, and its rate | ________________________________ |
| 4 | The day with the most calls, and its rate | ________________________________ |
| 5 | Is any day above the band? | ________________________________ |

You drew latency and tokens one above the other. What would you look for in the second chart if the first one jumped?

My answer: ________________________________________________________________

## 3. Find the drifting topic

Start with groundedness for all topics together. The band comes from the first two weeks:

```bash
python notebooks/lesson_10_2_pilot_monitor.py overall
```

Something moved in the second half of May. Which topic was it: baggage, fares, rebooking or refunds?

My guess: ________________________________________________________________

Now split it:

```bash
python notebooks/lesson_10_2_pilot_monitor.py drift_rule
```

| # | What to read | All topics together | The topic that moved |
|---|---|---|---|
| 1 | Its name | | ________________ |
| 2 | Mean of the first two weeks | ________________ | ________________ |
| 3 | Bottom of the band | ________________ | ________________ |
| 4 | Mean after that | ________________ | ________________ |
| 5 | First day of the shift | ________________ | ________________ |
| 6 | The day the rule fires | ________________ | ________________ |

How many days earlier does the topic's own rule fire?

My answer: ________________________________________________________________

Does the same topic also read worse? This compares the three evaluators, before and after the shift:

```bash
python notebooks/lesson_10_2_pilot_monitor.py fares_three
```

Which of the three fell, and what does that tell you about the answers? Where would you look next?

My answer: ________________________________________________________________

## 4. Try a touchier rule

Three standard deviations and three days in a row is patient. You could make it nervous: two standard deviations, and a single day is enough. What
else will fire?

My guess: ________________________________________________________________

```bash
python notebooks/lesson_10_2_pilot_monitor.py drift_rule --sd 2 --days 1
```

| # | What to read | Three deviations, three days | Two deviations, one day |
|---|---|---|---|
| 1 | The topics in `shifted` | ________________ | ________________ |
| 2 | The day it fires for the topic that moved | ________________ | ________________ |
| 3 | The day it fires for the other topic | Never | ________________ |
| 4 | That topic's mean, before and after | | ________________ |

Was the second alert drift, or noise? Look at its last row, then at the day it fired: `single_days_below_before` lists the days below the band
in the first two weeks. What does the touchier rule gain you, and what does it cost you?

My answer: ________________________________________________________________

## 5. Make an alert that emails you

Now a real one, on your own resource. What it costs, in US dollars, on Azure's public price list for East US 2
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 24, 2026:

| # | What you pay for | Price | This lab |
|---|---|---|---|
| 1 | A metric alert | Your first 10 monitored series are free, then $0.10 a month for each | Nothing. Yours watches one |
| 2 | Emails from an action group | The first 1,000 a month are free | Nothing |

### By hand first, without saving it

1. On the home page of the [Azure portal](https://portal.azure.com), click **Resource groups**, then `rg-ai103-lab`, then your Foundry resource. That's
   the line with the type **Foundry**, not **Foundry project**. In the menu, open **Monitoring**, and click **Metrics**.
2. Choose the metric **Azure OpenAI Requests**, and the last 30 days. Is the chart empty? Then your lab is new. Section 3 of Lab 10.1 fills it, for a
   fraction of a cent.
3. Click **Apply splitting**, and choose **StatusCode**. How many 429s do you have? ________
4. Take the splitting off. Click **Add filter**, and choose **StatusCode**, then `429`. Isn't it in the list? Then you had none in these days. Choose
   `200`, just to see the form.
5. Click **New alert rule**. What has the portal filled in already, and what's left for you?

   My answer: ________________________________________________________________

6. Leave the page without creating the rule. The script makes the same one, and with a script, you can read it back and delete it with one command.

### With the script

Tell the script which resource to use. If you skipped setup,
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your `<name>`:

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

**Who hears.** Create an action group with your own email address:

```bash
python notebooks/lesson_10_2_alerts.py group --email you@example.com
```

It prints the group, `ag-lab-10-2`, and your address. **Now check your inbox, and the spam folder.** Azure sends a new address a one-time passcode, and
you have 30 minutes to enter it. Without that, no alert reaches you. Too late? Open the group in the Azure portal, and select **Resend**.

Have you confirmed this address for another action group before? Then there's no passcode, only an email like ours: "You're now in the lab102 action
group". It came within a minute.

**When.** Read `create` in `notebooks/lesson_10_2_alerts.py`. How many throttled requests does it take, in how many minutes? Then create the alert, and
read it back:

```bash
python notebooks/lesson_10_2_alerts.py create
python notebooks/lesson_10_2_alerts.py show
```

| # | What to check in the answer | It should be | Yours |
|---|---|---|---|
| 1 | `enabled` | true | ________________ |
| 2 | `metric`, and its `dimension` | AzureOpenAIRequests, StatusCode 429 | ________________ |
| 3 | `operator` and `threshold` | GreaterThan, 5.0 | ________________ |
| 4 | `window_size` and `evaluation_frequency` | PT5M and PT1M: five minutes and one minute | ________________ |
| 5 | `action_group` | ag-lab-10-2 | ________________ |

**Optional: make it ring.** Do you still have the mini from Lab 10.1? Then set `FOUNDRY_PROJECT_ENDPOINT` as in its section 3, and throttle it again, for
a fraction of a cent. Your alert needs more than five 429s within five minutes, and this burst has given us 12 to 15 each time:

```bash
python notebooks/lesson_10_1_throttle_demo.py headers
```

Now watch your inbox. Our email came less than three minutes after the burst, with the subject "Azure: Activated Severity: 3 l10-2-throttled-requests".
Find the same three lines in yours:

| # | In the email | Ours | Yours |
|---|---|---|---|
| 1 | Value | 13 | ________________ |
| 2 | Operator | GreaterThan | ________________ |
| 3 | Threshold | 5 | ________________ |

When no more requests are throttled, Azure closes the alert by itself, and tells you. Ours sent "Azure: Deactivated Severity: 3
l10-2-throttled-requests" about nine minutes after the burst. You don't have to wait for it.

This counts your requests of the last 24 hours by status code. Does it show more 429s than your email? The email only counts five minutes:

```bash
python notebooks/lesson_10_2_alerts.py metrics
```

**Delete it.** This removes the alert, then the action group, and checks that both are gone:

```bash
python notebooks/lesson_10_2_alerts.py delete
```

You should see `"still_there": false`. Which of the pilot's signals would you put a real alert on first, and who should get the email?

My answer: ________________________________________________________________

## 6. Clean up

The alert and its group are gone already. **Are you going on with Module 10 in the next days?** Then keep your lab: Lab 10.3 needs the storage container
from Lab 9.1, and cleanup deletes that, too. Nothing in your lab costs money while it's idle, unless you still have a Basic search service from Module 9. This prints
its name if there is one:

```bash
az search service list -g rg-ai103-lab --query "[?sku.name=='basic'].name" --output tsv
```

**Otherwise clean up now.** Cleanup deletes the whole group `rg-ai103-lab` without asking:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 7. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, or a sign-in error | See rows 1, 2 and 4 of section 8 in Lab 4.1 |
| 2 | `--sd and --days only change` | The two options only work with `overall`, `by_topic` and `drift_rule` |
| 3 | `set AZ_RG and AZ_FOUNDRY first` | The variables live in one terminal window. Set them again in this one |
| 4 | `az cognitiveservices account show -g failed` | Copy the name again from the end of setup, and check that you're signed in: `az login` |
| 5 | `MissingSubscriptionRegistration` | Your subscription hasn't used Azure Monitor before. Run the command under this table, then try again |
| 6 | `ResourceNotFound` with `ag-lab-10-2` in the line, from `create` | The action group isn't there. Run `group` first |
| 7 | `ResourceNotFound` with `l10-2-throttled-requests` in the line, from `show` | The alert isn't there. Run `create` first |
| 8 | No passcode, or no alert email | Look in your spam folder, for mail from azure-noreply@microsoft.com, azureemail-noreply@microsoft.com or alerts-noreply@mail.windowsazure.com. An address that you've confirmed before gets no passcode |
| 9 | `metrics` prints `"requests_by_status_code": {}` | Your resource had no requests in the last 24 hours, or they aren't counted yet. Wait some minutes |
| 10 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

```bash
az provider register --namespace Microsoft.Insights --wait
```

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
