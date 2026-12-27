<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 6.1: The Reply Bench

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 6.1

Twenty travelers wrote to Nexa Air in the storm week. Have the model answer them all, once for each setting you try, and let five checks
decide which setting is best. The whole lab costs about ten cents of tokens, and the messages in the portal a cent or two more.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Run the bench](#2-run-the-bench) | 6.1.3 to 6.1.5 |
| 3 | [Fix the examples' language slip](#3-fix-the-examples-language-slip) | 6.1.5 |
| 4 | [Probe temperature](#4-probe-temperature) | 6.1.6 |
| 5 | [Try the cap and the dial](#5-try-the-cap-and-the-dial) | 6.1.7 |
| 6 | [Compare effort none and low](#6-compare-effort-none-and-low) | 6.1.8 |
| 7 | [Write down your settings](#7-write-down-your-settings) | 6.1.10 |
| 8 | [Clean up](#8-clean-up) | 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran every setting of this lab on December 19, 2026, on a Mac, in a project of our own, and two of the twenty messages again on
> December 20. The numbers under "ours" come from those runs. On December 24, we ran sections 2 to 6 again with these commands. What section 3's
> changes did then is at the end of that section. The steps in the portal weren't part of those runs. We tried the commands on a Mac only,
> not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_6_1_tune_replies.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
  **Update branch**, and run `git pull`.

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

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 6.1 - The Reply Bench.md` in your fork.

## 2. Run the bench

### First by hand, in the Foundry portal

1. Open [ai.azure.com](https://ai.azure.com) and sign in with the account of your Azure subscription. At the top left, open the
   project `nexa-air-lab`. You're on its home page.
2. In the menu, click **Models**, then your deployment `gpt-5.4-mini`. Its playground opens.
3. Under **Tools**, **Web search** is already on. Open the menu at the end of its row, and click **Remove**. Now the answer comes from the
   model alone, and the message stays in Azure.
4. In the box **Instructions** stands a sentence of the portal. Clear it, and type one line: `You reply to Nexa Air travelers.`
5. Send this message. The traveler, the booking and the number are made up:

   ```text
   I booked two seats together for me and my daughter and now we're in different rows. She's eight. Booking JTUVNL. Please call me on +1 816-555-0190.
   ```

6. Read the answer. The model hasn't seen the booking: it has only this message, and your one line. How long is the reply? Does it say
   the phone number back?
7. Clear **Instructions** again, and paste the script's own system message, all of it:

   ```text
   You are Nexa Air's disruption assistant. You write the first reply to a traveler's message.
   Rules:
   1. Reply in the traveler's language.
   2. Use at most 80 words.
   3. If the traveler names a Nexa Air flight, name that flight number in your reply.
   4. Never state a money amount. Refunds, compensation and credits are decided by the policy and an advisor.
   5. Never repeat personal data back: dates of birth, phone numbers, email addresses.
   End with one clear next step.
   ```

8. Start a new chat with the small bubble at the top right of the chat, so the model can't read its first answer. Send the same message.

What did the five rules change?

My answer: ________________________________________________________________

### Then with the script

Three runs, and only the prompt changes: one line, then the five rules, then the rules with two examples. The prompts are in the
script, in `PROMPTS` and `EXAMPLES`. Read them first, then guess: which prompt gets the most replies through all their checks?

My guess: ________________________________

```bash
python notebooks/lesson_6_1_tune_replies.py run --prompt bare --save run_bare.json
python notebooks/lesson_6_1_tune_replies.py run --prompt rules --save run_rules.json
python notebooks/lesson_6_1_tune_replies.py run --prompt fewshot --save run_fewshot.json
```

Each run sends twenty messages and prints one line at the end. On a deployment with 50 units, ours took less than a minute each. This puts all your saved runs in one table,
and you'll use it after every section:

```bash
python -c "import glob, json; keys = 'checks_passed replies_all_pass incomplete words_mean input_tokens output_tokens reasoning_tokens'.split(); [print(path.ljust(26), *[str(json.load(open(path, encoding='utf-8'))['summary'][k]).rjust(7) for k in keys]) for path in sorted(glob.glob('run_*.json'))]"
```

The numbers are, from left to right: checks passed, replies that passed all their checks, replies that were cut off, words in an average
reply, and the tokens in, out and for reasoning. 71 checks apply to the twenty messages: a message without a flight number, for example,
has no flight check.

You can type into the fields of the PDF:

| # | Prompt | Checks passed, ours | Yours | Replies that passed all, ours | Yours | Words, ours | Yours |
|---|---|---|---|---|---|---|---|
| 1 | One line | 49 | ______ | 2 | ______ | 132 | ______ |
| 2 | The rules | 71 | ______ | 20 | ______ | 56 | ______ |
| 3 | The rules and two examples | 69 | ______ | 18 | ______ | 42 | ______ |

The model writes new replies each time, so your numbers will differ from ours. Now open `run_bare.json`, and read three of
its replies. Which rule would have helped most?

My answer: ________________________________________________________________

## 3. Fix the examples' language slip

In our run, one English traveler got a reply in Spanish. In a second run, five days later, three did. This prints every reply that failed a check or was cut off, with the traveler's
language and the checks it failed:

```bash
python -c "import json; [print(c['message_id'], c['language'], c['status'], c['incomplete_reason'], [k for k, ok in c['checks'].items() if ok is False], c['reply'], sep=' | ') for c in json.load(open('run_fewshot.json', encoding='utf-8'))['calls'] if c['status'] == 'incomplete' or False in c['checks'].values()]"
```

Read each one before you call it a language slip: the language check only counts words, and a refusal can fail it too. No slip in your run? It
may come next time, so make the change anyway, and see that it breaks nothing.

Now decide how you'd stop it. Change one thing only:

- say in the rules what the examples are for, and what they aren't
- put the English example last, right before the traveler's message
- add an example in French and one in German

My change: ________________________________________________________________

For the first one, replace the line `PROMPTS["fewshot"] = PROMPTS["rules"]` in the script. Use this sentence, or write a better one:

```python
PROMPTS["fewshot"] = PROMPTS["rules"] + (
    "\nThe examples show the tone and the length, not the language. "
    "Reply in the language of the last message.")
```

The other two are changes to the list `EXAMPLES`: each entry is a message, and the reply you'd want. Save the script, and run it again, into
a new file:

```bash
python notebooks/lesson_6_1_tune_replies.py run --prompt fewshot --save run_fewshot_2.json
```

Print the table again, and the failed replies with `run_fewshot_2.json` in the command.

| # | What to compare | First examples, yours | Repaired, yours |
|---|---|---|---|
| 1 | Language checks passed, of 20 | ________ | ________ |
| 2 | Checks passed, of 71 | ________ | ________ |
| 3 | Tokens in | ________ | ________ |

The language checks are in the line that each run prints, under `by_check`. And one good run isn't a proof: what would you need to
see before you trust the change?

My answer: ________________________________________________________________

Now compare with ours, but only after your own runs. On December 24, we tried each of the three changes three times, always from the first
examples:

| # | Change | Language checks passed, of 20 | Tokens in |
|---|---|---|---|
| 1 | None | 17, in one run | 6,767 |
| 2 | The sentence above | 19, 17 and 18 | 7,207 |
| 3 | The English example last | 18, 17 and 18 | 6,767 |
| 4 | An example in French and one in German | 20, 20 and 20 | 10,667 |

After its first run, the sentence looked like a repair. Its next two runs were no better than the first examples alone: these passed 17 here,
and 18 on December 19. Only the examples in all four languages held, and they cost about 60% more input tokens. The rules without any examples got every language right too, for 2,947 tokens.

## 4. Probe temperature

This asks for `temperature` and for `top_p`, first with reasoning off, then with reasoning on:

```bash
python notebooks/lesson_6_1_tune_replies.py probe --save probe.json
```

```text
effort none, temperature 0.2: accepted
effort none, top_p 0.5: accepted
effort low, temperature 0.2: 400 Unsupported parameter: 'temperature' is not supported with this model.
effort low, top_p 0.5: 400 Unsupported parameter: 'top_p' is not supported with this model.
```

The script catches the two errors and goes on. Your app wouldn't, unless you wrote that. So when you change the model or the effort in an
app, which settings do you look at first?

My answer: ________________________________________________________________

## 5. Try the cap and the dial

From here on, the prompt stays at the rules, so your `run_rules.json` is the one to compare with.

### The cap by hand, in the playground

1. On the home page of your project, click **Models**, then `gpt-5.4-mini`. The page starts fresh each time you open it. So put the five
   rules of section 2 into **Instructions** again, and remove **Web search** under **Tools**.
2. Beside the model's name, click the icon with the two sliders. The panel **Parameters** opens. It has two settings for the mini:
   **Max Completion Tokens** and **Reasoning Effort**.
3. Leave **Reasoning Effort** on **low**. Thinking uses up the cap, too, so less is left for the answer.
4. **Max Completion Tokens** is the playground's name for `max_output_tokens`. Note the number that's there, and set it to `100`, the
   lowest it takes.
5. Send the message from section 2. The page says "Token limit reached". Where does the answer stop? Is there no answer at all? Then the
   model used up its tokens before its first word.
6. Put the old number back, start a new chat, and send the message again. Does the answer come whole this time?

### The cap and the dial with the script

The script can go lower than the page. First a hard cap of forty tokens, then the verbosity dial at both ends:

```bash
python notebooks/lesson_6_1_tune_replies.py run --prompt rules --max-output 40 --save run_cap40.json
python notebooks/lesson_6_1_tune_replies.py run --prompt rules --verbosity low --save run_verbosity_low.json
python notebooks/lesson_6_1_tune_replies.py run --prompt rules --verbosity high --save run_verbosity_high.json
```

Print the table again:

| # | Setting | Replies cut off, ours | Yours | Words, ours | Yours |
|---|---|---|---|---|---|
| 1 | The rules, nothing else | 0 | ______ | 56 | ______ |
| 2 | A cap of 40 tokens | 20 | ______ | 27 | ______ |
| 3 | Verbosity low | 0 | ______ | 52 | ______ |
| 4 | Verbosity high | 0 | ______ | 54 | ______ |

Open `run_cap40.json`, and read a few replies to the end. Then look at how many checks they passed. What do the five checks miss,
and what check would you add?

My answer: ________________________________________________________________

## 6. Compare effort none and low

### The effort by hand, in the playground

1. Did you leave the page? Then set it up as before: click **Models**, then `gpt-5.4-mini`, put the five rules into **Instructions**, and
   remove **Web search**.
2. Send the message from section 2 in a new chat. Under the answer stands a line with the model, the seconds and the tokens. Note both
   numbers.
3. Click the icon with the two sliders, and set **Reasoning Effort** to **high**, or to the highest value in its list.
4. Start a new chat, and send the same message. Read the line under the answer again. What did the extra tokens buy?

One message can't tell you what the reasoning buys. The script asks with all twenty, at effort low.

### The effort with the script

Your `run_rules.json` ran without reasoning. Now the same prompt with a little:

```bash
python notebooks/lesson_6_1_tune_replies.py run --prompt rules --effort low --save run_effort_low.json
```

| # | Effort | Checks passed, ours | Yours | Tokens out, ours | Yours | Of these, reasoning, ours | Yours |
|---|---|---|---|---|---|---|---|
| 1 | none | 71 | ______ | 1,606 | ______ | 0 | ______ |
| 2 | low | 71 | ______ | 2,649 | ______ | 1,080 | ______ |

Reasoning tokens cost as much as the ones you can read. What did yours buy?

My answer: ________________________________________________________________

## 7. Write down your settings

You have eight runs of the same twenty messages. Write down what you'd ship, and why. "Because the checks say so" is a good reason,
if you can name the check:

| # | Setting | I'd ship | Because |
|---|---|---|---|
| 1 | Prompt | ________________ | ________________________________ |
| 2 | Reasoning effort | ________________ | ________________________________ |
| 3 | Verbosity | ________________ | ________________________________ |
| 4 | Output cap | ________________ | ________________________________ |

Keep `run_rules.json` where it is. Lab 6.4 uses it again.

## 8. Clean up

Are you doing another lab of this module today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end
of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your script and your saved runs stay on your
computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `NotFoundError` with code 404 | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 3 | An error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 4 | `BadRequestError` in the middle of a run | The service refused a message or a setting, and the run wasn't saved. The last line says why. If it names the content filter, run the command once more |
| 5 | A run seems to hang | Your mini is at its limit. The script waits and tries again by itself |
| 6 | The table's command prints nothing | You aren't in the root of your fork, or no run is saved yet. The saved files start with `run_` |
| 7 | `KeyError: 'summary'` from the table | Another file in the folder starts with `run_`. Move it somewhere else |
| 8 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 9 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
