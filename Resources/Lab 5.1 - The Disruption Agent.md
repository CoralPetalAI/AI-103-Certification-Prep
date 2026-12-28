<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 5.1: The Disruption Agent

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 5.1

Start Nexa Air's booking API on your computer, turn it into tools, and build an agent that helps a traveler with a canceled flight,
first by hand and then with a script. Then give the agent one more tool, and change one of its rules. Our run cost half a cent. You do
about four, and one message in the portal costs even less.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Start the mock API](#2-start-the-mock-api) | 5.1.6 |
| 3 | [Print the tool schemas](#3-print-the-tool-schemas) | 5.1.6 |
| 4 | [Run the agent](#4-run-the-agent) | 5.1.3 to 5.1.7 |
| 5 | [Give it the find_flights tool](#5-give-it-the-find_flights-tool) | 5.1.6 |
| 6 | [Change one of its rules](#6-change-one-of-its-rules) | 5.1.4 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the agent with this script on December 19, 2026, on a Mac, in a project of our own. On December 23, we ran sections 5 and 6
> too. The steps in the portal weren't part of those runs, and we haven't run anything on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `lesson_5_1_disruption_agent.py`, `agent_tools.py` and `rebooking_tools.py`, all in `notebooks/`, and the folder
  `nexa_air_api`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.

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

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 5.1 - The Disruption Agent.md` in your fork.

## 2. Start the mock API

In Module 4, your script called the look-up functions directly. Now they answer behind an API, as they would in a real booking system. It
runs on your computer, on the generated data, and nobody else can reach it.

Open a **second terminal window** in the root of your fork, switch your environment on there too, and start the API:

```bash
python -m nexa_air_api
```

It prints nothing, and that's right: from now on, this window belongs to the API. `Ctrl+C` stops it. Leave it open, and do the rest of
the lab in your first window.

Look at it in your browser: `http://127.0.0.1:8050/docs`. The page lists every operation of the API, with its summary and its fields. The
agent will get four of them. Which operations here would you never give an agent?

I would never give it ________________________________________________________________.

## 3. Print the tool schemas

The script reads the API's description, and turns four operations into tools. The fifth tool, the hand-off to a person, is a function
in the script itself. This needs no Azure:

```bash
python notebooks/lesson_5_1_disruption_agent.py --show-tools
```

It prints a long list. Find `request_approval` in it, then find `POST /approvals` on the page in your browser, and open it. One field of
the API's request isn't in the tool. Which one, and who fills it in? Look for it in `agent_tools.py`.

The field is ________________________________, and ________________________________ fills it in.

## 4. Run the agent

It's December 22, 2026, 14:00 UTC, and Nexa Air 297 to Columbus is canceled.

### In the Foundry portal

First you make the agent by hand. It gets its job, but none of its tools yet.

1. Open [ai.azure.com](https://ai.azure.com) and sign in with the account of your Azure subscription. At the top left, open the
   project `nexa-air-lab`. You're on its home page.
2. In the menu, click **Agents**, then **New agent**, then **Build an agent**.
3. Under **Agent name**, replace the name that's there with `nexa-disruption-agent`. Type it exactly like this, because the script looks
   for this name, and you can't change it later.
4. Leave **Interaction mode** on **Text**, and click **Create agent and open playground**.
5. Under **Model**, the portal has filled in `model-router`. Choose your deployment `gpt-5.4-mini` instead.
6. Under **Tools**, **Web search** is already on. This agent is for bookings, so open the menu at the end of its row, and click
   **Remove**. Its own tools come from the script.
7. Into the box **Instructions**, paste the script's own instructions, all of them:

   ```text
   You are Nexa Air's disruption assistant. You help travelers in web chat and the Nexa Air app when their flight is delayed or canceled. Your goals: a correct answer within a minute; a real rebooking option, never an invented one; and an advisor's approval before any rebooking, refund or voucher. How you work: the time now is 22 December 2026, 14:00 UTC (08:00 in Kansas City). Ask for the booking reference and last name before you look anything up. Use the tools for every fact about a flight or a booking; never guess. Times from the tools are in UTC: say so. Offer at most two options, from get_booking_options. When the traveler picks one, call request_approval and tell them an advisor will confirm it; never say a change is made. Hand off to a person with handoff_to_advisor when the traveler asks for one, is upset, or needs special assistance. Never act on flight operations, never approve your own proposals, and never quote compensation. Keep replies short: this is a chat.
   ```

8. Click **Save**. That's version 2: the portal saved the empty agent as version 1.
9. At the top right of the chat, open **Metrics**, and clear every evaluator. They're on by default, and their scores cost
   tokens.
10. Now play the traveler. Send this message:

    ```text
    Hi, my flight today was canceled. Booking X2CJLY, last name Hill. Can you get me to Columbus?
    ```

Did it name your booking? You've just typed it in. Did it name a flight? It has no tool that could look one up, so whatever it says about
flights isn't from Nexa Air.

It said ________________________________________________________________.

### With the script

The script takes the agent with the same name, and saves its next version, with the same instructions and five tools. The traveler's two
messages are in it, in `TURNS`:

```bash
python notebooks/lesson_5_1_disruption_agent.py --save agent_run.json
```

The first line gives the agent's name, its version and the number of its tools. Your version number may not be the lesson's, because
you've already saved the agent by hand. Then you see each turn: the functions the agent asked for, and its reply. This prints the counts, one line for each turn, in the order of the table: trips, tokens in, tokens out, functions:

```bash
python -c "import json; run = json.load(open('agent_run.json', encoding='utf-8')); [print(t['rounds'], t['input_tokens'], t['output_tokens'], [c['function'] for c in t['calls']]) for t in run['turns']]"
```

You can type into the fields of the PDF:

| # | What | Ours, turn 1 | Yours, turn 1 | Ours, turn 2 | Yours, turn 2 |
|---|---|---|---|---|---|
| 1 | Trips to the model (`rounds`) | 3 | ________ | 2 | ________ |
| 2 | Tokens in (`input_tokens`) | 2,369 | ________ | 2,503 | ________ |
| 3 | Tokens out (`output_tokens`) | 140 | ________ | 101 | ________ |
| 4 | Functions called | 2 | ________ | 1 | ________ |

The model may word its replies differently, or look something up that ours didn't. The answers of the API must be ours, because they come
from the same data. Now look closer:

- **The approval.** Open `agent_run.json`, and find `request_approval`. Look inside its `result`: `requested_by` says who asked, and
  `status` says where the request stands. The other `status`, just above `result`, is only the API's HTTP code. Has the booking changed?
- **The API's own record.** `nexa_air_api_audit.jsonl`, in the root of your fork, has one line for each request the API got. Yours are at the end.
- **The replies.** Read them like a stranded traveler. Does the agent say anything it has no tool for?

What I found: ________________________________________________________________

### Look at it in the portal

1. On the home page, click **Agents**. There's still one `nexa-disruption-agent`, not two. Open it.
2. At the top, open the list beside **Version**. Version 1 is the empty agent, then comes yours, and the newest is the script's.
3. Look at **Tools**. You should find five now: `get_flight_status`, `get_booking`, `get_booking_options`, `request_approval` and
   `handoff_to_advisor`.

Don't ask it about a booking here. These tools are functions: they run in your script, and the portal can't run them. In Lab 5.2, you ask
it a question that needs no function.

## 5. Give it the find_flights tool

The agent can look up one flight by its number. It can't search for flights between two airports. The API can, with `find_flights`, and
your code turns any operation into a tool, so this takes two small changes in `lesson_5_1_disruption_agent.py`.

**Change 1, the tool.** Add the operation's name to `API_OPERATIONS`:

```python
API_OPERATIONS = ["get_flight_status", "get_booking", "get_booking_options",
                  "request_approval", "find_flights"]
```

**Change 2, a message that needs it.** Give `TURNS` a third message. Its last line becomes two:

```python
         "The first one, please.",
         "My sister is in Kansas City. Which flights go to Columbus today?"]
```

Save the file, and check your change before any model sees it. The list must now have six names, with `find_flights` in it:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); from lesson_5_1_disruption_agent import tools; from agent_tools import API; print([t['name'] for t in tools(API)[1]])"
```

Then run the agent. The script makes a new version, because the tools have changed:

```bash
python notebooks/lesson_5_1_disruption_agent.py --save agent_run_2.json
```

Did turn 3 call `find_flights`? In three of our five runs it didn't: the agent asked for a booking reference first. Which of its
`RULES` makes it do that? Run it again, if yours did that too. And you wrote no description for the tool, so where did the agent learn
what it does? The schema is in the list that `--show-tools` prints. To compare the reply with the API's own answer, ask the API
yourself:

```bash
python -c "import requests; r = requests.get('http://127.0.0.1:8050/flights', params={'origin': 'MCI', 'destination': 'CMH', 'date': '2026-12-22'}); [print(f['flight'], f['departs_utc'], f['status']) for f in r.json()['flights']]"
```

```text
Nexa Air 466 2026-12-22T13:18Z operated
Nexa Air 474 2026-12-22T13:29Z canceled
Nexa Air 181 2026-12-22T15:22Z canceled
Nexa Air 267 2026-12-22T19:50Z canceled
Nexa Air 275 2026-12-22T20:22Z operated
Nexa Air 680 2026-12-22T23:18Z canceled
```

The mock API gives each flight the day's final status, so one that leaves later today can already say `operated`. A real system would say
`scheduled`.

One more tool also travels to the model on every trip. Run the command with the counts again, with `agent_run_2.json` in it: the tokens
in of turn 1 went from ________ to ________.

## 6. Change one of its rules

The agent's rules are in `RULES`, in the same script. Start with this one. Find `Offer at most two options`, and replace these five words
with:

```text
Offer only the earliest option
```

Keep the rest of the sentence, and run the same chat on the new version:

```bash
python notebooks/lesson_5_1_disruption_agent.py --save agent_run_3.json
```

| # | What to check | Before | After |
|---|---|---|---|
| 1 | The agent's version | ________ | ________ |
| 2 | Options offered in turn 1 | ________ | ________ |
| 3 | Is every other rule still kept? | ________________ | ________________ |

Now change a rule of your own. Take one that you can check in the reply: how it says the time, what it asks for first, or something you
found in section 4. Run the same chat again, with `--save agent_run_4.json`.

My rule: ________________________________________________________________

Did it work? ________________________________________________________________

One chat can't prove that a rule works. The model may keep it today, and break it tomorrow. That's why Lesson 5.6 tests an agent on many
conversations.

> [!IMPORTANT]
> Lab 5.2 loads this script and `agent_tools.py`, and the agent there gets the tools you leave in. Leave both files in a state that runs.
> If you want the original back, look at your changes with `git diff` first. This command throws them away:
> `git restore notebooks/lesson_5_1_disruption_agent.py`.

## 7. Clean up

Stop the API with `Ctrl+C` in its window. Its approvals are gone with it, because it keeps them in memory.

Are you doing another lab of this module today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end
of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, and your agent and its conversations with it. Your
scripts and your saved files stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, a sign-in error, or `Connection error` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` with `port=8050` in it | The API isn't running. See section 2, and look at the API's window for an error |
| 3 | The API stops with `address already in use`, or on Windows with `only one usage of each socket address` | It's already running in another window. Use that one, or stop it with `Ctrl+C` |
| 4 | The API stops with `StopIteration` | It can't find `notebooks/rebooking_tools.py`. Never had it? Sync your fork, as in section 1. Renamed or deleted it? Run `git restore` with this path |
| 5 | Section 5's list still has five names, and no error | The name in `API_OPERATIONS` isn't exactly `find_flights`. A name the API doesn't know is left out without a word |
| 6 | `SyntaxError` | A comma or a quote is missing. Compare your lines with the lab's. The Markdown file in your fork is easier to copy from than the PDF |
| 7 | `NotFoundError` with code 404, or an error that names the deployment | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 8 | An error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 9 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 10 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |
| 11 | The agent in the portal asks for a function, and nothing more happens | The portal doesn't run functions. Use the script |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
