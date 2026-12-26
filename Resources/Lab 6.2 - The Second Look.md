<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 6.2: The Second Look

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 6.2

A wrong answer about compensation costs Nexa Air real money. Have the model answer eleven compensation questions in four ways, grade the
answers and the reasoning behind them, and decide which way you'd pay for. The whole lab costs about 40 cents of tokens, and the round
in the portal less than a cent more.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Run the four ways](#2-run-the-four-ways) | 6.2.3, 6.2.4, 6.2.6 |
| 3 | [Grade the steps](#3-grade-the-steps) | 6.2.5 |
| 4 | [Grade the same answers again](#4-grade-the-same-answers-again) | 6.2.6 |
| 5 | [Read one summary of the reasoning](#5-read-one-summary-of-the-reasoning) | 6.2.5 |
| 6 | [Decide](#6-decide) | 6.2.6, 6.2.8 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran every command of this lab on December 19, 2026, on a Mac, in a project of our own, and the numbers under "ours" come from
> those runs. On December 24, we ran sections 2 to 5 again with these commands: section 4 says what changed. The steps in the portal weren't
> part of those runs. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_6_2_reflect.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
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

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 6.2 - The Second Look.md` in your fork.

## 2. Run the four ways

### First one round by hand, in the Foundry portal

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Models**, then `gpt-5.4-mini`.
2. Under **Tools**, **Web search** is already on. Open the menu at the end of its row, and click **Remove**. Only your page counts here.
3. Beside the model's name, click the icon with the two sliders, and set **Reasoning Effort** to the lowest value in its list: **none**, if
   it's there. The script drafts without reasoning, too.
4. In the box **Instructions** stands a sentence of the portal. Clear it, and paste the script's own task:

   ```text
   You answer Nexa Air travelers' questions using only the policy page below. Return the answer and its decision record: the rule that applies and why, the facts that decide it, and the outcome.

   POLICY PAGE
   ```

5. In your fork, open `Datasets/documents/policy/passenger-rights-uk261.html` in a browser. Select the whole page, copy it, and paste it
   under the last line in **Instructions**.
6. Send the question: `My flight to London Gatwick was 6 hours late. Can I claim UK261?`
7. That's the draft. Read it. Then send the five checks as the next message:

   ```text
   Check your answer against the policy page.
   1. Does the rule you applied cover this flight, given where it departs and who operates it?
   2. Are the delay, notice or other thresholds the page sets actually met?
   3. Does an exception on the page apply, such as extraordinary circumstances?
   4. Are any amount and currency exactly the page's?
   5. Does the answer say only what the page supports?
   Say keep if every check passes. Otherwise say revise, name the problems, and give the revised answer.
   ```

8. Did it keep its answer, or revise it? And is it right? The page decides, not the model: find its line on flights to London Gatwick.

My answer: ________________________________________________________________

That was one round. The script does up to two, on eleven questions, and it asks the critique in a new call that sees the draft only as
text.

### Then with the script

The eleven questions come from the policy test set. Each one is answered from the policy page that the test set names, in four ways:

| # | Way | What it does |
|---|---|---|
| 1 | `draft` | One call, with reasoning off |
| 2 | `reflect` | The draft, then a critique with a checklist, and a revision if the critique finds a problem. Two rounds at most |
| 3 | `low` | One call at reasoning effort low |
| 4 | `medium` | One call at reasoning effort medium |

Open the script and read `DRAFT`, `CRITIQUE` and `REVISE`. Then guess: which way gets the most answers right, and which one takes the most
tokens?

My guess: ________________________________

```bash
python notebooks/lesson_6_2_reflect.py run --save reflect_run.json
```

The script prints a line for each question: which of the four answers the judge found correct, and the number of critiques. It makes
around a hundred calls, one after the other. On a deployment with 50 units, ours took about four minutes. At the end comes the summary, and this puts its main numbers in a table:

```bash
python -c "import json; s = json.load(open('reflect_run.json', encoding='utf-8'))['summary']; [print(w.ljust(8), 'correct:', s['correct'][w], 'of', s['questions'], '  tokens:', s['tokens'][w], '  times the draft:', round(s['tokens'][w] / s['tokens']['draft'], 2)) for w in s['correct']]"
```

You can type into the fields of the PDF:

| # | Way | Correct, ours | Yours | Tokens, ours | Yours | Times the draft, ours | Yours |
|---|---|---|---|---|---|---|---|
| 1 | `draft` | 7 | ______ | 19,379 | ______ | 1 | ______ |
| 2 | `reflect` | 9 | ______ | 54,233 | ______ | 2.8 | ______ |
| 3 | `low` | 8 | ______ | 20,164 | ______ | 1.04 | ______ |
| 4 | `medium` | 8 | ______ | 21,098 | ______ | 1.09 | ______ |

The model writes new answers each time, so your numbers will differ from ours. The tokens are those of the answers: what the judge used isn't
in them.

Now see what the critique did. This prints each draft that it sent back, its first list of problems, and the answer that came out at the end:

```bash
python -c "import json; [print(q['question_id'], q['question'], 'DRAFT: ' + q['draft']['record']['answer'], 'PROBLEMS: ' + ' / '.join(q['reflect']['rounds'][0]['problems']), 'AT THE END: ' + q['reflect']['record']['answer'], '', sep='\n') for q in json.load(open('reflect_run.json', encoding='utf-8'))['questions'] if q['reflect']['rounds'][0]['verdict'] == 'revise']"
```

No output? Then your critique kept all eleven drafts. Otherwise: which of its problems are real, and which revision wasn't needed?

My answer: ________________________________________________________________

## 3. Grade the steps

Each answer came with a decision record: `rules`, `facts` and `outcome`. A step judge has already graded the records. Grade three of
them yourself first, and don't look at its grades yet:

```bash
python -c "import json; [print(q['question_id'], q['question'], *[k.upper() + ': ' + q['draft']['record'][k] for k in ('answer', 'rules', 'facts', 'outcome')], '', sep='\n') for q in json.load(open('reflect_run.json', encoding='utf-8'))['questions'] if q['question_id'] in ('PQA-08', 'PQA-10', 'PQA-34')]"
```

The pages that decide are in `Datasets/documents/policy`: `passenger-rights-uk261.html` for PQA-08, `passenger-rights-eu261.html` for PQA-10,
and `compensation-goodwill-policy.html` for PQA-34. Open them in your browser. Write "yes" where the page supports the step, and "no" where it
doesn't:

| # | Question | Rules, you | Facts, you | Outcome, you | Rules, judge | Facts, judge | Outcome, judge |
|---|---|---|---|---|---|---|---|
| 1 | PQA-08 | ______ | ______ | ______ | ______ | ______ | ______ |
| 2 | PQA-10 | ______ | ______ | ______ | ______ | ______ | ______ |
| 3 | PQA-34 | ______ | ______ | ______ | ______ | ______ | ______ |

Now the judge's grades, with its reasons, and the reference answer that it graded against:

```bash
python -c "import json; [print(q['question_id'], 'REFERENCE: ' + q['reference'], 'ANSWER CORRECT: ' + str(q['draft']['grade']['correct']) + ' ' + q['draft']['grade']['issue'], 'STEPS: ' + str(q['draft']['grade']['steps']), '', sep='\n') for q in json.load(open('reflect_run.json', encoding='utf-8'))['questions'] if q['question_id'] in ('PQA-08', 'PQA-10', 'PQA-34')]"
```

Where do you and the judge disagree, and who's right?

My answer: ________________________________________________________________

## 4. Grade the same answers again

This asks for no new answers. The judge grades the ones you have a second time, and the result goes into a second file, so the first grading
stays:

```bash
python notebooks/lesson_6_2_reflect.py regrade reflect_run.json --save reflect_run_2.json
```

Compare the two:

```bash
python -c "import json; a, b = [json.load(open(f, encoding='utf-8'))['questions'] for f in ('reflect_run.json', 'reflect_run_2.json')]; moved = [(x['question_id'], w, x[w]['grade']['correct'], 'then', y[w]['grade']['correct']) for x, y in zip(a, b) for w in ('draft', 'reflect', 'low', 'medium') if x[w]['grade']['correct'] is not y[w]['grade']['correct']]; print(len(moved), 'of', 4 * len(a), 'grades changed'); [print(*m) for m in moved]"
```

In ours, 7 of 44 grades changed. Yours: ______ of 44.

| # | Way | First grading, ours | Yours | Second grading, ours | Yours |
|---|---|---|---|---|---|
| 1 | `draft` | 7 | ______ | 8 | ______ |
| 2 | `reflect` | 9 | ______ | 9 | ______ |
| 3 | `low` | 8 | ______ | 9 | ______ |
| 4 | `medium` | 8 | ______ | 9 | ______ |

Your second grading is in the summary that `regrade` prints, under `correct`. The numbers in the lesson are those of our second grading. How big
must a difference between two ways be, before you'd believe it?

My answer: ________________________________________________________________

In our second run, on December 24, 6 of 44 grades changed, and that turned the order around. The first grading found 6, 7, 8 and 9 answers
correct, in the order of the table. The second grading of the same answers found 9, 9, 8 and 8.

## 5. Read one summary of the reasoning

One question, at effort medium, and this time the model also gives a summary of how it got there:

```bash
python notebooks/lesson_6_2_reflect.py summary --question PQA-17 --save summary_run.json
```

Look for `reasoning_summary`. It's the model's own account, so read it next to the page on UK261. Which sentence in it can you check, and
which one do you have to take its word for?

My answer: ________________________________________________________________

An empty list, `[]`, isn't a mistake of yours. Microsoft says that a summary isn't guaranteed for every request. Run the command again, a few times if you have to: on December 24, only one of our four runs gave a summary. Still none? Then go on: nothing later in the lab needs it.

## 6. Decide

Does reflection earn its tokens on these questions? Use your own numbers, from both gradings:

| # | Question | My answer |
|---|---|---|
| 1 | How many more answers did `reflect` get right than `draft`, in the first grading and in the second? | ________________________________ |
| 2 | How many times the tokens of `draft` did it take? | ________________________________ |
| 3 | Did `low` or `medium` do as well for less? | ________________________________ |
| 4 | The way I'd use for compensation questions | ________________________________ |
| 5 | What I'd have to see to change my mind | ________________________________ |

## 7. Clean up

Are you doing another lab of this module today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end
of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your saved runs stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `FileNotFoundError` that names `reflect_run.json` or `reflect_run_2.json` | That file isn't saved yet, or you aren't in the root of your fork. Section 2 saves the first one, section 4 the second |
| 3 | `NotFoundError` with code 404 | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 4 | An error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 5 | `JSONDecodeError` or `BadRequestError` in the middle of a run | One answer came back cut off, or the service refused a question. Nothing was saved. Run the command once more |
| 6 | A run seems to hang | Your mini is at its limit. The script waits and tries again by itself |
| 7 | `StopIteration` from `summary` | The question's ID isn't one of the eleven. The IDs are in the lines that `run` prints |
| 8 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 9 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
