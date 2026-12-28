<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 4.5: The Evaluation Gate

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 4.5

Evaluate every answer the old policy pilot gave, check a sample for safety, and let a threshold decide whether it ships. Then add an
evaluator of your own, and put your app from Lab 4.3 through the same gate.

| # | Section | Lesson |
|---|---|---|
| 1 | [What it costs](#1-what-it-costs) | 4.5.4, 4.5.6 |
| 2 | [Before you start](#2-before-you-start) | 1.4, 1.5, 4.1 |
| 3 | [Evaluate the pilot](#3-evaluate-the-pilot) | 4.5.4, 4.5.5 |
| 4 | [Run the safety sample](#4-run-the-safety-sample) | 4.5.6 |
| 5 | [Put your saved run through the gate](#5-put-your-saved-run-through-the-gate) | 4.5.8 |
| 6 | [Add one more evaluator](#6-add-one-more-evaluator) | 4.5.3 |
| 7 | [Your own app at the gate](#7-your-own-app-at-the-gate) | 4.5.7, 4.5.8 |
| 8 | [Optional: the gate in your pipeline](#8-optional-the-gate-in-your-pipeline) | 4.5.8 |
| 9 | [Clean up](#9-clean-up) | 1.4.8 |
| 10 | [If something goes wrong](#10-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran both evaluations and the gate with these scripts between December 19 and 23, 2026, on a Mac, in a project of our own. We
> haven't run the third evaluator of section 6 yet, only checked the definition that the script sends. The pipeline job of section 8
> hasn't run on GitHub yet either. The steps in the portal weren't part of those runs.

## 1. What it costs

| # | What | Price | Who does the scoring |
|---|---|---|---|
| 1 | The pilot's answers, two evaluators | About $0.44 | Your mini. You pay for its tokens |
| 2 | The safety sample, 20 answers | Up to $2.60 | Microsoft's own models, at $0.02 for 1,000 tokens in and $0.06 for 1,000 out |
| 3 | The gate on a saved run | $0 | Your computer. It only counts |
| 4 | One more evaluator, on ten answers | Less than $0.10 | Your mini |
| 5 | Your app at the gate | About $0.21 | Your mini |
| 6 | One run of the pipeline job, optional | About $0.30, and the search service at $0.101 an hour | Your mini, after it has answered the sixty questions |

The prices are Microsoft's list prices for East US 2, from December 2026. The safety sample is the expensive one. With `--limit 5` it
costs about a quarter, and shows you the same thing.

## 2. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `lesson_4_5_evaluate_pilot.py` and `lesson_4_5_eval_gate.py` in `notebooks/`. If they aren't in your fork yet, open your
  fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- The script of Lab 4.3, in the same folder. The evaluation reads the policy pages with it.
- For section 7, `rag_test_set.json`, the file you saved in Lab 4.3. This lab doesn't need the search service.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Then set up your lab in Azure. If it's still there from an earlier lab, with the mini in it, go to the endpoint variable:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Deploy the mini, your judge in this lab:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --query properties.provisioningState --output tsv`.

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
`Resources/Lab 4.5 - The Evaluation Gate.md` in your fork.

## 3. Evaluate the pilot

In the lesson, you saw the form in the Foundry portal: **Evaluations**, in the menu, then **Create**. You can look at it there, as long as
you don't click **Submit**. A pipeline can't fill in a form, so yours starts from code:

```bash
python notebooks/lesson_4_5_evaluate_pilot.py quality --save pilot_quality.json
```

The first line gives you two IDs, one for the evaluation and one for the run. Keep it. The run happens in the cloud, so you can stop
waiting with `Ctrl+C`, and read the results later without paying again:

```bash
python notebooks/lesson_4_5_evaluate_pilot.py quality --fetch <eval_id> <run_id> --save pilot_quality.json
```

Our judge had 10 units, and the run took 45 minutes. Yours has 50. The run needs about 450,000 tokens, so it still takes nine minutes at
least.

When it's done, the script prints a summary. `rows` and `distinct` come from the data, so they should be 3,000 and 99. The rest is your
judge's verdict. You can type into the fields of the PDF:

| # | Field | What it counts | Groundedness | Relevance |
|---|---|---|---|---|
| 1 | `distinct_failed` | Different answers that failed | ________ | ________ |
| 2 | `rows_failed` | How often advisors got one of them | ________ | ________ |
| 3 | `rows_failed_compensation` | How many of those cite a compensation page | ________ | ________ |

Divide `rows_failed` for groundedness by 3,000. The pilot gave an answer that failed ________ percent of the time.

Then compare with our numbers in the lesson. Now read the failures, each with the page it cites and the judge's reason:

```bash
python -c "import json; [print(i['rows'], '|', i['cited_doc'], '|', i['query'], '|', i['response'], '|', i['results']['groundedness']['reason'], end='\n\n') for i in json.load(open('pilot_quality.json', encoding='utf-8'))['items'] if i['results']['groundedness']['passed'] is False]"
```

Pick two of them, and open the cited page in `Datasets/documents/policy/`. Do you agree with the judge?

| # | Question | What the page says | Is the judge right? |
|---|---|---|---|
| 1 | ________________________________ | ________________________________ | ________ |
| 2 | ________________________________ | ________________________________ | ________ |

### Read the same results in the portal

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Evaluations**, further down in the
   menu, then your evaluation, `policy-pilot-quality`. Each run is one line, with a score for every evaluator.
2. Open its run, `policy-pilot-quality-run`. Scroll down to the total for each evaluator. Are they the ones your script printed?
3. Below it, there's one line for each item. Find the question `RDU to Gatwick 6 hours late. UK261?` with the answer that starts with
   `Yes, £520`. The table shows ten items a page and has no search, so click **Next** until you see it. Read its groundedness score
   and the judge's reason. Do you agree with it? What does relevance say, beside it?
4. Find one answer that failed groundedness and passed relevance. Why did relevance pass?

It passed because ________________________________________________________________.

## 4. Run the safety sample

```bash
python notebooks/lesson_4_5_evaluate_pilot.py safety --limit 20 --save pilot_safety.json
```

While it runs, look at `criteria()` in the script. The quality evaluators get a judge, `{"model": JUDGE}`. The safety evaluators don't.
Why?

Open `pilot_safety.json` and compare one `score` with its `threshold`. Then do the same in `pilot_quality.json`. For quality, a good score is
____________________ the threshold. For safety, it's ____________________.

## 5. Put your saved run through the gate

This part costs nothing, and needs no pipeline. The gate reads the run you saved, and decides:

```bash
python notebooks/lesson_4_5_eval_gate.py --results pilot_quality.json --threshold 0.9
```

A pipeline doesn't read the words. It reads the exit code of the command, and stops at anything but 0. Ask for it right after the gate:

**Windows**

```powershell
echo $LASTEXITCODE
```

**Mac and Linux**

```bash
echo $?
```

Now look at your pass rate, and choose a second threshold, a number between 0 and 1: one that makes the gate change its mind.

```bash
python notebooks/lesson_4_5_eval_gate.py --results pilot_quality.json --threshold <yours>
```

| # | Threshold | Pass rate | Gate | Exit code |
|---|---|---|---|---|
| 1 | 0.9 | ________ | ________ | ________ |
| 2 | ________ | ________ | ________ | ________ |

The pilot didn't get any better between the two runs. Only your line moved. Where would you draw it for answers that travelers rely on?

I would set the threshold to ________, because ________________________________________.

## 6. Add one more evaluator

Coherence asks whether an answer reads well and makes sense from start to end. The lesson says a made-up answer can pass it. How many of the ten
answers will pass? Guess before you try. My guess: ______ of 10

You find every evaluator in one list, in the portal. On the home page, click **Evaluations**, in the menu, then the tab **Evaluator
catalog**. Each line is one evaluator: its name, what it measures, and its category. Find **Coherence**, and read what it measures.

In `lesson_4_5_evaluate_pilot.py`, find the list for `quality` in `criteria()`. It ends with `})]`. Put a comma in the place of that last `]`,
and add a third evaluator under it:

```python
                C(type="azure_ai_evaluator", name="coherence",
                  evaluator_name="builtin.coherence",
                  initialization_parameters={"model": JUDGE},
                  data_mapping={"query": "{{item.query}}", "response": "{{item.response}}"})]
```

It gets the question and the answer, like relevance, and not the page. Ten answers are enough to see what it does:

```bash
python notebooks/lesson_4_5_evaluate_pilot.py quality --limit 10 --save pilot_coherence.json
```

This shows the scores next to each other, with the question and the answer:

```bash
python -c "import json; [print(', '.join(n + ' ' + str(r['score']) for n, r in i['results'].items()), '|', i['query'], '|', i['response'], end='\n\n') for i in json.load(open('pilot_coherence.json', encoding='utf-8'))['items']]"
```

Look at the answers that groundedness failed. What did coherence say about them?

Coherence tells me ________________________________, and it doesn't tell me ________________________________.

Every evaluator you add reads every answer again, and you pay for its tokens. So add one only for a question you want answered.

## 7. Your own app at the gate

Do you still have `rag_test_set.json` from Lab 4.3? Then your own app goes through the same gate. This starts a new evaluation, so it takes a
few minutes. Let it finish, even though its first line speaks of `--fetch`: the gate can't fetch a run later, so if you stop it, you pay
again.

```bash
python notebooks/lesson_4_5_eval_gate.py --answers rag_test_set.json --threshold 0.9 --save gate_app.json
```

This time the gate checks three rules, because the test set knows which questions have an answer:

| # | Rule | The limit | Yours |
|---|---|---|---|
| 1 | Answers that pass groundedness | At least 90% | ________________ |
| 2 | Questions the library can't answer, answered anyway | None | ________ |
| 3 | Questions the library answers, refused anyway | At most 10% | ________ |

The gate said ____________________. If it failed, which rule stopped it, and what would you change in the `INSTRUCTIONS` of Lab 4.3's script?

If you kept the evaluator of section 6, it runs here too. The gate only looks at groundedness.

## 8. Optional: the gate in your pipeline

You need the pipeline of Lab 3.3 for this, with its agent, and the search service, the embedding deployment and the index of Lab 4.3
(sections 3 and 4 there). Then the gate becomes the third job of `.github/workflows/foundry-cicd.yml`. It's in the file already. GitHub skips it until you add the variable of step 3.

Open the file and find the job `evaluate`. What does `needs: agent` do? Which step gets the sign-in, and where is the key?

**When does it run?** When a push to `main` changes the app, `notebooks/lesson_4_3_rag_app.py`. But this is one workflow with three jobs. So it
also runs when something in `infra` or `nexa-triage` changes, or `azure.yaml`, or the workflow file itself, and each time all three
jobs run, just as when you click **Run workflow**. That's about $0.30 a run, so start it on purpose.

1. **The mini's units.** When the template has changed, or your lab is new, the first job sets your mini to the number in the template. The
   sixty questions need 50 units, so change the mini's `capacity` to `50` in `infra/main.bicep`, and save the file.
2. **Two roles for the pipeline's identity.** Its `AZURE_CLIENT_ID` is in your fork's variables. If you deleted it
   there, add it again: section 5.3 of Lab 3.3 has a command that prints it. This role lets the identity search your index:

   ```bash
   az role assignment create --assignee <AZURE_CLIENT_ID> --role "Search Index Data Reader" --scope $(az search service show -g rg-ai103-lab -n <name>-search --query id --output tsv)
   ```

   The other one is **Foundry User**, from section 7 of Lab 3.3, step 6. If you've cleaned up since then, give it again. Both can take up to ten
   minutes to work.
3. **The variable.** Add `SEARCH_ENDPOINT` in the same place as the others, with the value `https://<name>-search.search.windows.net`. It shows
   up in the run logs, and in a public fork others may read them. That's fine for an address: without a role, nobody gets in.
4. **A change to the app.** Edit one sentence of `INSTRUCTIONS` in `notebooks/lesson_4_3_rag_app.py`. Then commit both files and push:

   ```bash
   git add infra/main.bicep notebooks/lesson_4_3_rag_app.py
   git commit -m "Change the policy app, and let the gate decide"
   git push
   ```

5. **The result.** The three jobs run one after the other, and the first one alone can take more than ten minutes. Open **Actions** on GitHub,
   click **Foundry platform CI/CD**, then your run, then the job `evaluate`. Its last step prints the three rules of section 7. If that step is red, the gate has stopped your release. That's its job.
6. **Switch it off.** Delete the variable `SEARCH_ENDPOINT` first. Then delete the search service today, with section 8 of Lab 4.3. For the
   identity, section 8 of Lab 3.3 tells you when to keep it, and how to remove it.

## 9. Clean up

Did you start section 8, and stop halfway? Do its step 6 first: the search service costs $0.101 an hour until you delete it.



Are you doing Lab 4.6 today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end of the last lab you
do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, with your project and the evaluations in it. The files
you saved stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 10. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, a sign-in error, or `Connection error` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | Nothing happens for a long time after the line with the IDs | That's normal. The judge can only read as many tokens a minute as you gave it. Check that your mini has 50 units. This prints the number: `az cognitiveservices account deployment show -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --query sku.capacity` |
| 3 | `evaluation run ended failed` | The rest of the line says why. Check that the deployment is called `gpt-5.4-mini`. If your role is new, wait up to ten minutes, and start again |
| 4 | `AuthenticationError` with code 401, or `PermissionDeniedError` with code 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 5 | `KeyError: 'results'`, or a `KeyError` with a question and an answer in it, after `--fetch` | The command didn't load the same answers as the run. `'results'` means it loaded more: you left out `--limit`, or gave a larger one. A question and an answer mean that the run holds others: your `--limit` is smaller, or the IDs belong to another run, like the gate's. Use the same word, `quality` or `safety`, and the same `--limit` as when you started it. Fetching again costs nothing |
| 6 | `gate: fail` | That's a result, not an error |
| 7 | One answer has no verdict | The judge gave none for it. The gate counts it as not passed |
| 8 | `FileNotFoundError` from the gate | It needs a file you saved: section 3 of this lab, or section 6 of Lab 4.3 |
| 9 | `SyntaxError` after section 6 | Check the comma and the last `]` in `criteria()` |
| 10 | GitHub skips the job `evaluate` | The variable `SEARCH_ENDPOINT` is missing, or one of the first two jobs was skipped or failed |
| 11 | `Run the policy app on the test set` stops with code 429 | The mini has fewer than 50 units. See step 1 in section 8 |
| 12 | The same step stops with `Forbidden`, or with code 401 or 403 | A role from section 8 isn't active yet. Wait up to ten minutes, then click **Re-run failed jobs** |
| 13 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 14 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
