<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 8.3: The Translation Desk

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 8.3

Advisors read English, and more than one traveler in eight writes in another language. Translate a week of messages three ways, and check that no
booking reference got lost. Then go the other way, with Nexa Air's own glossary, and price each way. This lab costs about 22 cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Count the languages](#2-count-the-languages) | 8.3.3 |
| 3 | [The storm week, three ways](#3-the-storm-week-three-ways) | 8.3.4, 8.3.5 |
| 4 | [Check the codes, then check your check](#4-check-the-codes-then-check-your-check) | 8.3.5 |
| 5 | [The policy lines, with the glossary](#5-the-policy-lines-with-the-glossary) | 8.3.6 |
| 6 | [Score the terms](#6-score-the-terms) | 8.3.6 |
| 7 | [Price each way](#7-price-each-way) | 8.3.7 |
| 8 | [Clean up](#8-clean-up) | 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of section 3 on December 19, 2026, and of section 5 on December 20, on a Mac, in a project of our own, once each. The numbers under "ours"
> come from those runs. On December 24, we ran sections 2 to 7 again with these commands. The second version of the check found every code
> again, and the terms kept were 19, 32 and 33. Your messages are the same as ours, but translations can differ from run to run. We tried
> the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Two scripts in `notebooks/`: `lesson_8_3_translate_messages.py`, and `lesson_8_1_extract_messages.py` from Lab 8.1, which the first one
  loads. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`. You don't need any
  result of Lab 8.1.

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
The role covers Translator too, and Translator runs on the same resource. Only the mini needs a deployment:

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
| 1 | Translator's neural model | 10.00 for a million characters | About 16 cents |
| 2 | The mini, in and out, in Translator and in your own prompt | 0.825 and 4.95 for a million tokens | About 6 cents |

Every run of a command is paid again. Nothing costs money while it's idle.

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of sections 4 and 7, from
`Resources/Lab 8.3 - The Translation Desk.md` in your fork.

## 2. Count the languages

How big is the job? This reads all 24,000 messages in our 2026 sample, and calls nothing in Azure:

```bash
python notebooks/lesson_8_3_translate_messages.py languages
```

Your shares must be the same as ours, because the data is the same.

| # | Language | Share, in percent |
|---|---|---|
| 1 | Spanish | ________________ |
| 2 | French | ________________ |
| 3 | German | ________________ |
| 4 | All three together | ________________ |

## 3. The storm week, three ways

In the storm week, 107 messages weren't in English. First read `translator` in the script. What does a target get when a language model
does the work, and what does `allowFallback` do there?

My answer: ________________________________________________________________

### By hand, in the portal

Translate one of them yourself first, for under a cent:

1. On your project's home page in the [Foundry portal](https://ai.azure.com), click **Services**, then **Translator**, then **Text translation**.
2. Leave the neural model chosen. Microsoft's name for it is Azure-MT. Then paste this message:

   ```text
   Reservé dos asientos juntos para mí y mi hija y ahora estamos separadas. Tiene ocho años. Reserva SQ5Z8E.
   ```

3. Choose **English** as the target, and translate.
4. Read the last line. What did "Reserva" become, and what should it say? ________________________

### With the script

Now translate all of them into English: with Translator's neural model, with Translator and your mini, and with a prompt of your own. It takes about four
minutes, because the script waits six seconds after each text that goes to the mini through Translator. That's why this way gets the first eight
messages of each language only:

```bash
python notebooks/lesson_8_3_translate_messages.py inbound --save run_inbound.json
```

Read one message all three ways. It's "Mi maleta no llegó a Paris y nadie sabe dónde está. No tengo nada para mañana. Reserva LFTMST.":

```bash
python -c "import json; c = next(c for c in json.load(open('run_inbound.json', encoding='utf-8'))['calls'] if c['message_id'] == 'MSG022811'); print(c['nmt']['text'], c['translator_llm']['text'], c['prompt'], sep='\n\n')"
```

Which one would you want on your screen as an advisor, and why?

My answer: ________________________________________________________________

## 4. Check the codes, then check your check

An advisor can't help without the booking reference and the flight number. So a script looks for both in every translation:

```bash
python notebooks/lesson_8_3_translate_messages.py score run_inbound.json
```

It counts twice. The first version of the check wants every code exactly as written: its numbers end with `_exact`. The second one is what we
use now:

| # | Way | Codes | First version, ours | Yours | Second version, ours | Yours |
|---|---|---|---|---|---|---|
| 1 | Neural, `nmt_codes_kept` | 137 | 117 | ______ | 137 | ______ |
| 2 | Your prompt, `prompt_codes_kept` | 137 | 131 | ______ | 137 | ______ |
| 3 | Translator with the mini, `subset_translator_llm_codes_kept` | 30 | 28 | ______ | 30 | ______ |

So are twenty codes lost in the neural translations, or none? Look for yourself. Save this as `notebooks/my_check_test.py`:

```python
"""Lab 8.3: what the first check flagged, and a test for the second one."""
import json

import lesson_8_3_translate_messages as lab

calls = json.load(open("run_inbound.json", encoding="utf-8"))["calls"]
flagged = []
for c in calls:
    codes, kept = lab.codes_kept(c["text"], c["nmt"]["text"], exact=True)
    if kept < codes:
        flagged.append(c)
print(len(flagged), "translations flagged by the first version. Three of them:")
for c in flagged[:3]:
    print("-", c["text"], "\n ", c["nmt"]["text"])

# A check has to find a real loss, too: so damage a good translation on purpose
c = next(c for c in calls if c["message_id"] == "MSG022883")
good = c["nmt"]["text"]
tests = {
    "as it came back": good,
    "another flight number": good.replace("137", "173"),
    "no booking reference": good.replace("SHDCLQ", ""),
}
print("\nThe second version, codes in the message and codes kept:")
for name, text in tests.items():
    print("-", name, lab.codes_kept(c["text"], text))
```

```bash
python notebooks/my_check_test.py
```

What did the first version trip over?

My answer: ________________________________________________________________

| # | Test of the second version | Ours | Yours |
|---|---|---|---|
| 1 | As it came back | (2, 2) | ____________ |
| 2 | Another flight number | (2, 1) | ____________ |
| 3 | No booking reference | (2, 1) | ____________ |

Now add a fourth line to `tests`, with damage of your own that you think could slip through. Did it?

My answer: ________________________________________________________________

## 5. The policy lines, with the glossary

Now out of English. Replies should use Nexa Air's own words, and they're in the Chief Customer Officer's glossary. Open
`Datasets/documents/engagement/glossary.md`, and print the eleven policy lines, each with one of its terms. This is free:

```bash
python notebooks/lesson_8_3_translate_messages.py lines
```

Translate them into Spanish, French and German, the same three ways. The neural model gets no glossary, Translator with the mini gets the terms
of the line as reference pairs, and your prompt gets the whole glossary as a table. It takes about five minutes:

```bash
python notebooks/lesson_8_3_translate_messages.py outbound --save run_outbound.json
```

## 6. Score the terms

Is the glossary's word in each translation? Endings may change, the word may not:

```bash
python notebooks/lesson_8_3_translate_messages.py score run_outbound.json
```

| # | Way | Terms kept, of 33, ours | Yours |
|---|---|---|---|
| 1 | Neural, `nmt_terms_ok` | 19 | ______ |
| 2 | Translator with the mini, `translator_llm_terms_ok` | 31 | ______ |
| 3 | Your prompt, `prompt_terms_ok` | 33 | ______ |

`misses` names the terms, such as `de:refund`. This prints one of them, the glossary's word first, then the three translations in the order of
the table. For another miss, change `de` and `refund` at the start:

```bash
python -c "import json; lang, term = 'de', 'refund'; r = json.load(open('run_outbound.json', encoding='utf-8')); n = [x['term'] for x in r['lines']].index(term) + 1; line = r['results'][lang]['L%02d' % n]; print(next(g[lang] for g in r['glossary'] if g['en'] == term), line['nmt']['text'], line['translator_llm']['text'], line['prompt'], sep='\n\n')"
```

Is the neural model's word wrong, or only not Nexa Air's? And why does the term check run after every translation, also after the one that got the
glossary?

My answer: ________________________________________________________________

## 7. Price each way

Each way counts something else: the neural model characters, the mini tokens. Your run has the usage of all three. Save this as
`notebooks/my_translation_prices.py`:

```python
"""Lab 8.3: what 10,000 messages cost each way, from the usage in run_inbound.json."""
import json

CHARACTER = 10.00 / 1_000_000                              # US dollars, Translator
TOKEN_IN, TOKEN_OUT = 0.825 / 1_000_000, 4.95 / 1_000_000  # US dollars, the mini

run = json.load(open("run_inbound.json", encoding="utf-8"))
calls = run["calls"]
characters = sum(c["nmt"]["usage"]["sourceCharacters"] for c in calls)
few = [c["translator_llm"]["usage"] for c in calls if c["translator_llm"]]
tokens_in = sum(u["instructionTokens"] + u.get("sourceTokens", 0) for u in few)
tokens_out = sum(u["responseTokens"] + u.get("targetTokens", 0) for u in few)
own = run["prompt_usage"]

ways = {
    "Neural": (characters * CHARACTER, len(calls)),
    "Translator with the mini": (tokens_in * TOKEN_IN + tokens_out * TOKEN_OUT, len(few)),
    "Your prompt": (own["input_tokens"] * TOKEN_IN + own["output_tokens"] * TOKEN_OUT,
                    len(calls)),
}
for name, (dollars, messages) in ways.items():
    print(f"{name}: {dollars / messages * 10_000:.2f} US dollars for 10,000 messages")
```

```bash
python notebooks/my_translation_prices.py
```

| # | Way | US dollars for 10,000 messages, ours | Yours |
|---|---|---|---|
| 1 | Neural | 11.16 | __________ |
| 2 | Translator with the mini | 4.88 | __________ |
| 3 | Your prompt | 2.44 | __________ |

Two ways use the same mini. Why is one of them so much cheaper?

My answer: ________________________________________________________________

Which way do you choose for messages into English, which for replies out of it, and what else counts for you besides the price?

My answer: ________________________________________________________________

## 8. Clean up

Are you doing Lab 8.4 today? Then keep the lab and the mini: they cost nothing while they're idle. Clean up at the end of the last lab
you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, the mini with it. Translator goes with the resource.
Your files stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | An error with code 401, 403, 404 or 429, or `TypeError: 'NoneType' object is not subscriptable` | See rows 2 to 5 of section 8 in Lab 8.1 |
| 3 | `FileNotFoundError` with `lesson_8_1_extract_messages.py` | The script of Lab 8.1 is missing, or it has another name. Never had it? Sync your fork, as in section 1. Renamed or deleted it? Run `git restore notebooks/<script>.py`, with the name from the error |
| 4 | `inbound` or `outbound` stops with `HTTPError: 400` | Translator can't find your mini. Check that the deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 5 | The script stands still for minutes, then `RuntimeError: Translator kept failing` | Your mini turned too many requests away. The end of the message says why. Check that it has a capacity of 50, and that nothing else is using it |
| 6 | `FileNotFoundError` with a file that starts with `run_` | You ran a step without `--save`, or you aren't in the root of your fork |
| 7 | `score` stops with `AssertionError` | The run belongs to other data. Run `python generate_data.py`, then the step again |
| 8 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
