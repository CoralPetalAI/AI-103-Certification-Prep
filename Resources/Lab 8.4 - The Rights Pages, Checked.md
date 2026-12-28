<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 8.4: The Rights Pages, Checked

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 8.4

The General Counsel wants the passenger-rights pages summarized for advisors, and every answer has to match the page. Summarize them two
ways, and let a script check amounts, headings, length and what's missing. Then test the model on a route question, pull claims into fields,
and let the flights table fill what the travelers didn't write. Lesson 2.2 picked `gpt-5.4` for these summaries. Here you test the cheaper
`gpt-5.4-mini` first, and the checks show where it falls short. This lab costs about seven cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 8.1 |
| 2 | [Summarize the pages two ways, and check them](#2-summarize-the-pages-two-ways-and-check-them) | 8.4.3, 8.4.4 |
| 3 | [Ask the route question, and score it](#3-ask-the-route-question-and-score-it) | 8.4.5 |
| 4 | [Extract the claims two ways, and score every field](#4-extract-the-claims-two-ways-and-score-every-field) | 8.4.6 |
| 5 | [Fill the missing cities from the flights table](#5-fill-the-missing-cities-from-the-flights-table) | 8.4.6 |
| 6 | [Clean up](#6-clean-up) | 1.4.8 |
| 7 | [If something goes wrong](#7-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran every model call of the script once, on December 19, 2026, on a Mac, in a project of our own. The numbers under "ours" come from
> those runs. On December 24, we ran sections 2 to 5 again with these commands. Sections 2 and 3 say what was different then. A model doesn't
> write the same text twice, so yours will differ. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `notebooks/lesson_8_4_domain_outputs.py` and `notebooks/lesson_8_1_extract_messages.py`: the first one signs in through the
  second. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Set up your lab in Azure. If it's still there from Lab 8.1, with `gpt-5.4-mini` deployed, go to the endpoint variable. Setup can take 15
minutes or more when Azure is slow:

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

**What it costs, before your first paid call.** `gpt-5.4-mini` costs $0.825 for a million input tokens and $4.95 for a million output
tokens: Data Zone Standard, East US 2, in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026.
Our summaries cost 2.9 cents, the four routes 1.6 cents and the claims 1.7 cents. The two prompts by hand add about a cent. You pay again whenever you run a command that calls the
model. The checks run on your computer and cost nothing.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 8.4 - The Rights Pages, Checked.md` in your fork.

## 2. Summarize the pages two ways, and check them

### By hand, in the portal

Try both prompts on one page first, for about a cent:

1. On your project's home page in the [Foundry portal](https://ai.azure.com), click **Models**, then `gpt-5.4-mini`.
2. Clear the box **Instructions**. Under **Tools**, open the menu at the end of the row **Web search**, and click **Remove**. Now nothing comes
   in from the web.
3. Send the plain prompt, with the EU261 page under it. This prints both:

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; print(lab.PLAIN, lab.page_text('passenger-rights-eu261'), sep=chr(10)*2)"
   ```

4. Pick one amount in the answer. Where in the page does it stand? How long did you look? ________
5. Start a new chat. If web search is back, remove it again. Into the box **Instructions**, paste the domain prompt. The first command prints
   it. Then send only the page's text, which the second one prints:

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; print(lab.DOMAIN)"
   ```

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; print(lab.page_text('passenger-rights-eu261'))"
   ```

6. Now each rule should come with its heading. Look up the same amount again. How long now? ________

### With the script

Read `PLAIN`, `DOMAIN` and `SUMMARY_SCHEMA` in `notebooks/lesson_8_4_domain_outputs.py`. The same three pages go to both prompts:

```bash
python notebooks/lesson_8_4_domain_outputs.py summaries --save run_summaries.json
```

**Amounts, headings and words.** The first two numbers in each line count amounts and time limits that aren't on the page, for the plain and
the domain summary. The next two are the domain summary's rules, and those with a heading that the page doesn't have. The last two are the
words of both:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; [print(p, '| not on the page:', len(s['plain_numbers_not_on_page']), len(s['domain_numbers_not_on_page']), '| rules:', s['domain_rules'], '| headings not on the page:', len(s['domain_sections_not_on_page']), '| words:', s['plain_words'], s['domain_words']) for p, s in lab.score('run_summaries.json').items()]"
```

| # | Page | Not on the page, plain and domain: ours, yours | Rules: ours, yours | Headings not on the page: ours, yours | Words, plain and domain: ours, yours |
|---|---|---|---|---|---|
| 1 | US Department of Transportation | 0 and 0, ________ | 12, ____ | 0, ____ | 625 and 350, __________ |
| 2 | UK261 | 0 and 0, ________ | 5, ____ | 0, ____ | 593 and 245, __________ |
| 3 | EU261 | 0 and 0, ________ | 11, ____ | 0, ____ | 662 and 386, __________ |

Don't expect our counts. On December 24, the same command gave us 16, 22 and 15 rules, and domain summaries of 499, 542 and 421 words. Again,
every number was on its page, and every heading too.

**The word limit.** The prompt asks for at most 30 words a rule, and the schema can't enforce that. This prints every rule that's longer. We
got four on the UK page and four on the EU page:

```bash
python -c "import json; [print(p['page'], '|', len(x['rule'].split()), 'words |', x['section'], '|', x['rule']) for p in json.load(open('run_summaries.json', encoding='utf-8'))['pages'] for x in p['domain']['answer']['rules'] if len(x['rule'].split()) > 30]"
```

Longer than 30 words, yours: ________

**The missing sections.** This prints each heading that got no rule. Ours were 5, 8 and 6, in the order of the table:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; [print(p, '|', h) for p, s in lab.score('run_summaries.json').items() for h in s['domain_sections_without_rule']]"
```

Some of them hold no rule, such as "Examples". Open the pages in `Datasets/documents/policy/` in your browser: their names start with
`passenger-rights`. Which missing section would an advisor need most, and what could go wrong at the desk without it?

My answer: ________________________________________________________________

**Read before you trust.** A right number can still stand in the wrong sentence, and no check here sees that. Take two rules of your
domain summary, read their sections on the page, and compare. Also look at the first and the last line of a plain summary:

```bash
python -c "import json; [print(l) for p in json.load(open('run_summaries.json', encoding='utf-8'))['pages'] for l in (p['page'], p['plain']['text'].splitlines()[0], p['plain']['text'].splitlines()[-1], '')]"
```

My two rules, right or not: ________________________________________________________________

## 3. Ask the route question, and score it

The same question for four routes: a traveler arrived five hours late because of a technical fault. Before you ask the model, write down what
the three pages say. Which rules apply, and how much can the traveler claim?

| # | Route | Rules that apply, by the pages | The amount, by the pages |
|---|---|---|---|
| 1 | Kansas City to Los Angeles | ____________________ | ____________________ |
| 2 | Manchester to Raleigh-Durham | ____________________ | ____________________ |
| 3 | Raleigh-Durham to Paris | ____________________ | ____________________ |
| 4 | Rome to Raleigh-Durham | ____________________ | ____________________ |

```bash
python notebooks/lesson_8_4_domain_outputs.py routes --save run_routes.json
```

This scores the four answers. `route_truth` in the script knows the pages' own rule, and no model is asked:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; [print(' to '.join(c['route']), '| model:', c['got'], '| code:', c['truth'], '|', 'right' if c['ok'] else 'WRONG') for c in lab.score('run_routes.json')['calls']]"
```

| # | Route | The model's amount, ours | The model's amount, yours | Rules right, yours | Amount right, yours |
|---|---|---|---|---|---|
| 1 | Kansas City to Los Angeles | None | ________ | ________ | ________ |
| 2 | Manchester to Raleigh-Durham | £260, wrong | ________ | ________ | ________ |
| 3 | Raleigh-Durham to Paris | None | ________ | ________ | ________ |
| 4 | Rome to Raleigh-Durham | €600 | ________ | ________ | ________ |

Now read each answer's reason next to its amount. In ours, the two didn't agree on the flight from Manchester:

```bash
python -c "import json; [print(' to '.join(c['route']), '|', c['answer']['compensation'], '|', c['answer']['reason']) for c in json.load(open('run_routes.json', encoding='utf-8'))['calls']]"
```

On December 24, ours got two routes wrong: Manchester in the same way, and Paris, where the model added EU261 and €600. Its reason said that
EU261 doesn't apply.

All four right in your run? Then ask again, once or twice, for 1.6 cents each time. Would you let this model name the amount to a traveler
after four right answers? After forty?

My answer: ________________________________________________________________

## 4. Extract the claims two ways, and score every field

Read `EXTRACT_SCHEMA`, `ZERO` and `FEW` in the script. The first twenty storm-week messages about compensation go to the model twice, once
with the one-line instruction and once with rules and three worked examples. That's 40 short calls, one after the other:

```bash
python notebooks/lesson_8_4_domain_outputs.py extract --save run_extract.json
```

The check compares each field with the message's own words. It also reads the flights table, so give it up to a minute:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; s = lab.score('run_extract.json'); [print(k.ljust(20), s['zero'][k], s['few'][k]) for k in s['zero']]"
```

| # | Right out of 20 | One line, ours | Yours | Rules and examples, ours | Yours |
|---|---|---|---|---|---|
| 1 | `request` | 20 | ____ | 20 | ____ |
| 2 | `flight_number` | 20 | ____ | 20 | ____ |
| 3 | `departure_city` | 20 | ____ | 20 | ____ |
| 4 | `stated_delay_hours` | 20 | ____ | 20 | ____ |
| 5 | `booking_reference` | 20 | ____ | 20 | ____ |
| 6 | `all`, every field of a message | 20 | ____ | 20 | ____ |
| 7 | `input_tokens`, for all 20 | 2,488 | ______ | 9,028 | ______ |

Less than 20 somewhere? This prints each message with a miss, then what the message says and what the model wrote. No output means no miss:

```bash
python -c "import sys, json; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; [print(w, '|', c['text'], '|', lab.truth_fields(c['text']), '|', c[w]['answer']) for c in json.load(open('run_extract.json', encoding='utf-8'))['calls'] for w in ('zero', 'few') if lab.truth_fields(c['text']) != c[w]['answer']]"
```

What did the rules and the examples buy on these messages? And how would you find the kind of message where they'd pay off?

My answer: ________________________________________________________________

## 5. Fill the missing cities from the flights table

Some travelers name only their flight. The model left the city empty, as it should. The flight number is enough for your code: it looks the
route up in the flights table, and the route decides the rules. This prints what each traveler wrote and what the code adds:

```bash
python -c "import sys, json; sys.path.insert(0, 'notebooks'); import lesson_8_4_domain_outputs as lab; [print(c['few']['answer']['request'], '|', c['text'][:70], '|', f) for c in json.load(open('run_extract.json', encoding='utf-8'))['calls'] if (f := lab.fill_route(c['few']['answer']))]"
```

| # | What to look for | Ours | Yours |
|---|---|---|---|
| 1 | Messages that got a city from the table | 10 | ________ |
| 2 | New claims among them | 3 | ________ |
| 3 | Rules that apply | US DOT, on all ten | ________ |
| 4 | Flights that land in the EU | 1, Nexa Air 23 to Barcelona | ________ |

Nexa Air 23 flies to Spain. Why does EU261 not apply? And which function in the script would you show the General Counsel to prove it?

My answer: ________________________________________________________________

## 6. Clean up

The lab costs nothing while it's idle. Doing Lab 8.5 or Lab 8.6 today? Then keep it, and clean up at the end of the last lab you do. The
three `run_` files stay on your computer either way.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, the deployment with it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 7. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, code 401, 403 or 404, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See section 8 of Lab 4.1 |
| 2 | `FileNotFoundError` with `lesson_8_1_extract_messages.py` in the path | The script of Lab 8.1 is missing, or it has another name. Never had it? Click **Sync fork**, then **Update branch** on GitHub, and run `git pull`. Renamed or deleted it on your computer? Run the command under this table, in the root of your fork |
| 3 | `FileNotFoundError` with a name that starts with `run_` | Run the command with `--save` and that name first, to its end |
| 4 | `RateLimitError` with code 429 | Your deployment gets more tokens than it may take in a minute. Wait a minute, then run the command again |
| 5 | `AssertionError` with `passenger-rights` or `MSG` in the last line | The page or the message in the run isn't the one in your `Datasets`. Run `python generate_data.py`, then the command with `--save` again |
| 6 | The deployment fails with `InsufficientQuota`, or with a message about the model's version | See rows 1 to 3 of section 7 in Lab 2.2 |
| 7 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

```bash
git restore notebooks/lesson_8_1_extract_messages.py
```

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
