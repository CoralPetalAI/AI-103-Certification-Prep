<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 8.1: Two Ways to Read a Message

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 8.1

Travelers write to Nexa Air in four languages. Read the same 32 messages twice, once with a model and your own schema and once with Azure
Language, and let a script score both. Then have both summarize a whole day, and check the model's counts. This lab costs about 16 cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Measure the topic mix](#2-measure-the-topic-mix) | 8.1.7 |
| 3 | [The same messages, twice](#3-the-same-messages-twice) | 8.1.4, 8.1.5 |
| 4 | [Score both](#4-score-both) | 8.1.4, 8.1.5 |
| 5 | [Summarize one day](#5-summarize-one-day) | 8.1.6 |
| 6 | [Check the model's counts](#6-check-the-models-counts) | 8.1.6 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the model and Azure Language on December 19, 2026, on a Mac, in a project of our own, once each. The numbers under "ours" come
> from those runs. On December 24, we ran sections 2 to 6 again with these commands. Azure Language got the same scores, and the model's
> were one or two higher or lower. Your messages are the same as ours, but a model's answers can differ from run to run. We tried the
> commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_8_1_extract_messages.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
  **Update branch**, and run `git pull`.

Section 2 needs no model and no Azure. You can do it first, as soon as your environment is on.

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

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to work.
The role covers Azure Language too, and Azure Language runs on the same resource: there's nothing more to create. Only the mini needs a
deployment:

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

**What it costs, before your first paid call.** These are the prices for East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026:

| # | What you pay for | US dollars | This lab |
|---|---|---|---|
| 1 | The mini, in and out | 0.825 and 4.95 for a million tokens | About 2 cents |
| 2 | Azure Language: entities, key phrases | 1.00 for a thousand text records, each | About 6 cents |
| 3 | Azure Language: summaries | 2.00 for a thousand text records, each | About 7 cents |

A text record holds up to 1,000 characters. Every run of a command is paid again. Nothing costs money while it's idle.

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of section 6, from
`Resources/Lab 8.1 - Two Ways to Read a Message.md` in your fork.

## 2. Measure the topic mix

Before you pay a model for topics, look at what the data has already. Which three topics do travelers write about most?

My guess: ________________________________________________________________

```bash
python notebooks/lesson_8_1_extract_messages.py mix
```

This reads all 24,000 messages in our 2026 sample, and calls nothing in Azure. Your shares must be the same as ours, because the data is the same.

| # | Topic | Share |
|---|---|---|
| 1 | ______________________________ | ______ |
| 2 | ______________________________ | ______ |
| 3 | ______________________________ | ______ |

Look at `MIX` in the script. Where does each message's topic come from? And when would you need a model for it after all?

My answer: ________________________________________________________________

## 3. The same messages, twice

The test set is the first eight messages of the storm week in each language. Read `SCHEMA` and `INSTRUCTIONS` in the script first. Strict
mode holds the answers to the schema. What can still be wrong in them?

My answer: ________________________________________________________________

### By hand, in the portal

Read one message yourself first, for under a cent:

1. On your project's home page in the [Foundry portal](https://ai.azure.com), click **Models**, then `gpt-5.4-mini`.
2. Clear the box **Instructions**. Under **Tools**, open the menu at the end of the row **Web search**, and click **Remove**. The script has
   instructions of its own, and no web search.
3. Into the box **Instructions**, paste what this prints:

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_1_extract_messages as lab; print(lab.INSTRUCTIONS)"
   ```

4. Send this message:

   ```text
   Cancelaron mi vuelo Nexa Air 350 del 21/12 y me dieron uno dos días después. No me sirve, necesito llegar a Des Moines antes. Reserva 4V6N3T.
   ```

5. Start a new chat, and send it again. Does the topic have the same name, and the JSON the same shape, both times? Your app would have to
   rely on it. That's what `SCHEMA` in the script is for.

   My answer: ________________________________________________________________

### With the script

Now the model reads the 32 messages, one call each. It takes about a minute:

```bash
python notebooks/lesson_8_1_extract_messages.py llm --save run_llm.json
```

And Azure Language reads the same ones. This is faster, because it takes five messages in one request:

```bash
python notebooks/lesson_8_1_extract_messages.py language --save run_language.json
```

Here's one message, "Just reached Copper, nice! Does the free standard seat apply to my booking LXWV5W?", both ways. First the model's
answer, then the entities and the key phrases of Azure Language:

```bash
python -c "import json; a, b = [next(c for c in json.load(open(f, encoding='utf-8'))['calls'] if c['message_id'] == 'MSG022795') for f in ('run_llm.json', 'run_language.json')]; print(json.dumps(a['answer'], indent=1)); print(json.dumps(b['entities'], indent=1)); print(b['key_phrases'])"
```

| # | What to look for | The model | Azure Language |
|---|---|---|---|
| 1 | A topic from your list | ____________________ | ____________________ |
| 2 | The booking reference, and its type | ____________________ | ____________________ |
| 3 | Copper, and its type | ____________________ | ____________________ |
| 4 | A confidence score | ____________________ | ____________________ |

Copper is a tier of NexaMiles. In our run, the model called it a city.

## 4. Score both

A script compares every answer with what it can check: the topic with the reason that the advisor recorded, the numbers with what's written
in the message, and the cities with Nexa Air's airport list.

```bash
python notebooks/lesson_8_1_extract_messages.py score run_llm.json run_language.json
```

| # | Found | Of | The model, ours | Yours | Azure Language, ours | Yours |
|---|---|---|---|---|---|---|
| 1 | Flight numbers, `flight_found` | 14 | 14 | ______ | 7 | ______ |
| 2 | Booking references, `booking_found` | 24 | 23 | ______ | 1 | ______ |
| 3 | Cities, `city_found` | 13 | 13 | ______ | 13 | ______ |
| 4 | Topics, `topic_ok` | 32 | 27 | ______ | None to compare | |

Azure Language gives no topic, so its `topic_ok` is always 0. And its flight numbers come back as plain numbers, never as flights.

This prints the messages where your model and the advisor chose different topics:

```bash
python -c "import json, sys; sys.path.insert(0, 'notebooks'); import lesson_8_1_extract_messages as lab; said = {m: t for m, _, t, _ in lab.sample()}; [print(c['message_id'], '| the model:', c['answer']['topic'], '| the advisor:', said[c['message_id']], '|', c['text']) for c in json.load(open('run_llm.json', encoding='utf-8'))['calls'] if c['answer']['topic'] != said[c['message_id']]]"
```

Pick two of them. Who's right, the model or the advisor?

My answer: ________________________________________________________________

## 5. Summarize one day

On December 22, the storm's worst day, 149 messages came in English. The model gets all of them in one prompt, and returns three themes
with a count each. Azure Language gets the same text as a job, and summarizes it in two ways. This can take a minute or two:

```bash
python notebooks/lesson_8_1_extract_messages.py digest --save run_digest.json
```

Now read all three:

```bash
python -c "import json; d = json.load(open('run_digest.json', encoding='utf-8')); print(json.dumps(d['llm']['answer'], indent=1, ensure_ascii=False)); print('EXTRACTIVE', *d['extractive'], sep='\n- '); print('ABSTRACTIVE', *d['abstractive'], sep='\n- ')"
```

Which of the three would you give to the Chief Customer Officer? And is there a claim in it that no traveler made?

My answer: ________________________________________________________________

## 6. Check the model's counts

The advisors recorded the reason of every contact, so your code can count for itself. Save this as `notebooks/my_count_check.py`:

```python
"""Lab 8.1: the model's counts for one day, against the recorded reasons."""
import json
from collections import Counter

import lesson_8_1_extract_messages as lab

digest = json.load(open("run_digest.json", encoding="utf-8"))
with lab.connect() as con:
    recorded = Counter(topic for _, topic, _ in con.sql(lab.DAY).fetchall())

for theme in digest["llm"]["answer"]["themes"]:
    topic = theme["topic"]
    print(f"{topic}: the model {theme['message_count']}, recorded {recorded[topic]}")
print("The biggest three in the data:", recorded.most_common(3))
```

```bash
python notebooks/my_count_check.py
```

| # | Topic | The model, ours | Recorded | Your model |
|---|---|---|---|---|
| 1 | Rebooking and changes | 21 | 33 | ______ |
| 2 | Refunds and credits | 15 | 24 | ______ |
| 3 | Baggage | 15 | 25 | ______ |

The recorded counts are the same for you. If your model named another topic, write it into its row. Is your model's order of the three the right one? And which part of this report would you leave to
the model, and which to your code?

My answer: ________________________________________________________________

## 7. Clean up

Keep `notebooks/lesson_8_1_extract_messages.py` as it is, and don't rename it: the scripts of Labs 8.2 to 8.6 load it.

Are you doing Lab 8.2 today? Then keep the lab and the mini: they cost nothing while they're idle. Clean up at the end of the last lab
you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, the mini with it. Azure Language goes with the
resource. Your files stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `llm` or `digest` stops with `NotFoundError` | Check that the deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 3 | An error with code 401 or 403, from `llm`, `language` or `digest` | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 4 | `language` stops with `TypeError: 'NoneType' object is not subscriptable` | The script can't read your resource's name from the variable. Copy `projectEndpoint` again from the end of setup |
| 5 | `RateLimitError`, or `HTTPError` with code 429 | Too many requests at once. The script has tried several times already. Wait a minute, then run the command again |
| 6 | `digest` stops with `KeyError: 'extract'` | The summarization job failed in Azure. Run the command again |
| 7 | `FileNotFoundError` with a file that starts with `run_` | You ran a step without `--save`, or you aren't in the root of your fork |
| 8 | `score` stops with `AssertionError` and a message's number | The run belongs to other data. Run `python generate_data.py`, then `llm` and `language` again |
| 9 | Summaries or key phrases are refused after March 31, 2029 | Microsoft retires both from Azure Language on that day. Entity recognition stays |
| 10 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
