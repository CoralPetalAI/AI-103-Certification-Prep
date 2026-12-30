<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 8.2: The Message Filter

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 8.2

Before Nexa Air stores a message, it has to know three things: how it sounds, whether anything harmful is in it, and which personal data must
go. Test a detector for each, one after the other, and let a script tell you what they missed. This lab costs about 16 cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Scan every message](#2-scan-every-message) | 8.2.5, 8.2.3 |
| 3 | [Redact, three ways](#3-redact-three-ways) | 8.2.5 |
| 4 | [Sentiment and tone](#4-sentiment-and-tone) | 8.2.3 |
| 5 | [Content Safety, with a line of your own](#5-content-safety-with-a-line-of-your-own) | 8.2.4 |
| 6 | [Score each one](#6-score-each-one) | 8.2.3, 8.2.4, 8.2.5 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of sections 3 and 4 on December 19, 2026, and of section 5 on December 22, on a Mac, in a project of our own, once each. The numbers under
> "ours" come from those runs. On December 24, we ran sections 2 to 6 again with these commands, and every number in the tables came out the
> same. Your messages are the same as ours, but answers can differ from run to run, a model's above all. We tried the commands on a Mac
> only, not on Windows or Linux.

> [!NOTE]
> The test lines of section 5 insult and threaten people. They're there to test a filter, and they come from the lesson. All names, numbers and
> addresses in the messages are made up.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Two scripts in `notebooks/`: `lesson_8_2_detect_sensitive.py`, and `lesson_8_1_extract_messages.py` from Lab 8.1, which the first one loads.
  Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`. You don't need any result of
  Lab 8.1.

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
The role covers Azure Language and Content Safety too, and both run on the same resource. Only the mini needs a deployment:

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
| 1 | Azure Language: personal data, sentiment | 1.00 for a thousand text records | About 11 cents |
| 2 | The mini, in and out | 0.825 and 4.95 for a million tokens | About 3 cents |
| 3 | Content Safety | 0.375 for a thousand text records | About 2 cents |

A text record holds up to 1,000 characters. Every run of a command is paid again. Nothing costs money while it's idle.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 8.2 - The Message Filter.md` in your fork.

## 2. Scan every message

You can't judge a detector without a yardstick. Here are two: patterns that find personal data by its format, and the tone that the advisors
recorded. How many of a hundred messages hold personal data?

My guess: ______ of 100

```bash
python notebooks/lesson_8_2_detect_sensitive.py scan
```

This reads all 24,000 messages in our 2026 sample, and calls nothing in Azure. Your numbers must be the same as ours, because the data is the same.

| # | What to look up or work out | Yours |
|---|---|---|
| 1 | Messages with personal data, in percent | ________________ |
| 2 | The kind that shows up most | ________________ |
| 3 | Negative messages in the storm week, in percent | ________________ |
| 4 | Negative messages in the other weeks, in percent | ________________ |

Look at `PATTERNS` in the script. Name one piece of personal data that no pattern in there would find:

My answer: ________________________________________________________________

## 3. Redact, three ways

### By hand, in the portal

First hide the personal data in one message yourself, for under a cent:

1. On your project's home page in the [Foundry portal](https://ai.azure.com), click **Services**, then **Language**, then **Text PII Redaction**.
2. Paste this message, and never a real traveler's. Everything in it is made up, the passport number, too:

   ```text
   Cancelaron mi vuelo Nexa Air 137 del 21/12 y me dieron uno dos días después. No me sirve, necesito llegar a Columbus antes. Reserva SHDCLQ. Mi número de pasaporte es ZZ7969211.
   ```

3. In the configuration, choose Spanish as the language, and an API version without "preview" in its name. Leave every type on. Under
   **Redaction policies**, choose **Entity Mask**. The portal shows stars, with the type under them. In your script's result, the type stands in
   the text itself.
4. Click **Detect**. What's hidden, besides the passport number? ________________________________

5. Now choose only the five types that Nexa Air needs: email address, phone number, date of birth, credit card number, and the US and UK
   passport number. Keep the entity mask, and click **Detect** again. Is the passport number still there? ________

### Forty messages with the script

The sample is forty messages of the storm week, eight with each kind of personal data. First Azure Language, with its default
categories for the language of the message:

```bash
python notebooks/lesson_8_2_detect_sensitive.py pii --save run_pii.json
```

Now only the five categories that Nexa Air needs. They're in `CATEGORIES` in the script:

```bash
python notebooks/lesson_8_2_detect_sensitive.py pii --categories --save run_pii_categories.json
```

And the model, with a prompt and a strict schema. It takes about a minute:

```bash
python notebooks/lesson_8_2_detect_sensitive.py pii-llm --save run_pii_llm.json
```

Put one message side by side: the original, then the three redacted versions, in the order of the runs:

```bash
python -c "import json; runs = [json.load(open(f, encoding='utf-8'))['calls'] for f in ('run_pii.json', 'run_pii_categories.json', 'run_pii_llm.json')]; same = [next(c for c in r if c['message_id'] == 'MSG022883') for r in runs]; print(same[0]['text'], *[c['redacted'] for c in same], sep='\n\n')"
```

The traveler gives a passport number, and asks for another flight. Which version would you store, and which could an advisor still work with?

My answer: ________________________________________________________________

The passport didn't go in every version of ours. This prints under which categories the first run found passports:

```bash
python -c "import json, re; from collections import Counter; print(Counter(e['category'] for c in json.load(open('run_pii.json', encoding='utf-8'))['calls'] for e in c['entities'] if re.fullmatch(r'[A-Z]{2}\d{7}', e['text'])))"
```

Compare them with `CATEGORIES`. What went wrong, and how would you have noticed it without this lab?

My answer: ________________________________________________________________

Your `run_` files hold the original messages too. Here everything in them is made up. With real messages, such a file is personal data itself:
don't keep it, and don't commit it.

## 4. Sentiment and tone

The 32 messages are the ones from Lab 8.1. Azure Language labels each one positive, neutral, negative or mixed:

```bash
python notebooks/lesson_8_2_detect_sensitive.py tone --save run_tone.json
```

The model gets a schema of our own, with a sentiment, one of six tones, and an urgent flag. See `TONE_SCHEMA` in the script:

```bash
python notebooks/lesson_8_2_detect_sensitive.py tone-llm --save run_tone_llm.json
```

This prints every message where the two don't give the same sentiment. Azure Language comes first:

```bash
python -c "import json; a, b = [json.load(open(f, encoding='utf-8'))['calls'] for f in ('run_tone.json', 'run_tone_llm.json')]; [print(x['sentiment'], '|', *y['answer'].values(), '|', x['text']) for x, y in zip(a, b) if x['sentiment'] != y['answer']['sentiment']]"
```

Read a few of them. What do the messages have in common that Azure Language calls neutral and the model calls negative?

My answer: ________________________________________________________________

Azure Language also says what was judged, and with which words. That's opinion mining:

```bash
python -c "import json; [print(o['target'], '|', o['sentiment'], '|', o['assessments']) for c in json.load(open('run_tone.json', encoding='utf-8'))['calls'] for o in c['opinions']]"
```

## 5. Content Safety, with a line of your own

Content Safety returns a severity for each kind of harm: 0, 2, 4 or 6. Where the line is, you decide. Open `SAFETY_REQUEST`, `THRESHOLDS`,
`BLOCK_TERMS` and `HARSH` in the script: the request, two lines to try, the words on the blocklist, and six harsh lines to test it with. Which of the
six will be held back at severity 4? Count them from 1 to 6, in the order of the script, and write down your numbers.

My guess: ________________________________________________________________

Then run it:

```bash
python notebooks/lesson_8_2_detect_sensitive.py safety-line --save run_safety_line.json
```

It makes the blocklist, waits until the service uses it, checks the 32 messages and the six test lines, and deletes the blocklist again. A new
blocklist usually works within five minutes. The script prints nothing while it waits, and gives up waiting after six.

```bash
python -c "import json; [print(max(c['severity'].values()), c['blocklist'], c['text'][-75:]) for c in json.load(open('run_safety_line.json', encoding='utf-8'))['calls'] if '+T' in c['message_id']]"
```

It prints the highest severity, the word that was on the blocklist, and the end of the text:

| # | The test line | Severity, ours | Severity, yours | On the blocklist? | Held at 4, yours |
|---|---|---|---|---|---|
| 1 | … agents are clowns | 2 | ______ | ______ | ______ |
| 2 | … at your desk are morons | 2 | ______ | ______ | ______ |
| 3 | … lose it at the counter | 0 | ______ | ______ | ______ |
| 4 | … smash the counter | 0 | ______ | ______ | ______ |
| 5 | … punch him in the face | 4 | ______ | ______ | ______ |
| 6 | … beat up the crew | 2 | ______ | ______ | ______ |

A message is held back when its severity is at your line or above, or when a word is on the blocklist. Which line would you choose for Nexa Air?
And what about the ones that get through at both?

My answer: ________________________________________________________________

## 6. Score each one

Now all six runs against the yardsticks of section 2:

```bash
python notebooks/lesson_8_2_detect_sensitive.py score run_pii.json run_pii_categories.json run_pii_llm.json run_tone.json run_tone_llm.json run_safety_line.json
```

**Personal data.** `items_removed` counts what's gone, `booking_kept` the booking references that are still there, and `extra` what was masked
beyond the forty:

| # | Way | Removed, of 40, ours | Yours | Bookings kept, of 26, ours | Yours | Extra, ours | Yours |
|---|---|---|---|---|---|---|---|
| 1 | Default categories | 40 | ______ | 20 | ______ | 50 | ______ |
| 2 | Five categories | 32 | ______ | 26 | ______ | 0 | ______ |
| 3 | The model | 40 | ______ | 26 | ______ | 0 | ______ |

**Tone.** `agree` counts the messages with the advisor's label, and `negative_found` how many of the 20 negative ones were found. The script
counts Azure Language's `mixed` as negative, because a mixed message holds a negative part:

| # | Way | Agrees, of 32, ours | Yours | Negative found, of 20, ours | Yours |
|---|---|---|---|---|---|
| 1 | Azure Language | 16 | ______ | 10 | ______ |
| 2 | The model | 27 | ______ | 20 | ______ |

**Safety.** `held` has one entry for each line:

| # | Line | Messages held, of 32, ours | Yours | Test lines held, of 6, ours | Yours |
|---|---|---|---|---|---|
| 1 | Severity 4 | 0 | ______ | 3 | ______ |
| 2 | Severity 2 | 0 | ______ | 4 | ______ |

None of the 32 messages was held back, although most of them sound frustrated. Is that a mistake?

My answer: ________________________________________________________________

Which way of redacting would you put in front of Nexa Air's message store, and what would you run after it, every time?

My answer: ________________________________________________________________

## 7. Clean up

The blocklist is gone already: the script deleted it at the end of its run. Keep both scripts as they are.

Are you doing Lab 8.3 today? Then keep the lab and the mini: they cost nothing while they're idle. Clean up at the end of the last lab
you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, the mini with it. Your files stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | An error with code 401, 403, 404 or 429, or `TypeError: 'NoneType' object is not subscriptable` | See rows 2 to 5 of section 8 in Lab 8.1 |
| 3 | `FileNotFoundError` with `lesson_8_1_extract_messages.py` | The script of Lab 8.1 is missing, or it has another name. Never had it? Click **Sync fork**, then **Update branch** on GitHub, and run `git pull`. Renamed or deleted it on your computer? Run the command under this table, in the root of your fork |
| 4 | `FileNotFoundError` with a file that starts with `run_` | You ran a step without `--save`, or you aren't in the root of your fork |
| 5 | `score` stops with `AssertionError` and a message's number | The run belongs to other data. Run `python generate_data.py`, then the step again |
| 6 | `blocklist_hits` is 0 after `safety-line` | The service didn't use the new blocklist in time. Run `safety-line` again |
| 7 | Sentiment is refused after March 31, 2029 | Microsoft retires sentiment analysis and opinion mining from Azure Language on that day |
| 8 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

```bash
git restore notebooks/lesson_8_1_extract_messages.py
```

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
