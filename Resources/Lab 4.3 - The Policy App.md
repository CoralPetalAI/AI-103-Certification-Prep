<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 4.3: The Policy App

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 4.3

Build Nexa Air's policy search on a service of your own, ask it a question, run the sixty questions of the test set, and read every
miss. Plan about an hour, and do it in one sitting: the search service costs about $0.10 an hour from the moment it exists.

| # | Section | Lesson |
|---|---|---|
| 1 | [What it costs](#1-what-it-costs) | 4.3.5, 4.3.11 |
| 2 | [Before you start](#2-before-you-start) | 1.4, 1.5, 4.1, 4.3.2b |
| 3 | [Create the search service and the embedding deployment](#3-create-the-search-service-and-the-embedding-deployment) | 4.3.4, 4.3.5 |
| 4 | [Build the index](#4-build-the-index) | 4.3.4, 4.3.5 |
| 5 | [Ask a question](#5-ask-a-question) | 4.3.5, 4.3.6 |
| 6 | [Run the whole test set](#6-run-the-whole-test-set) | 4.3.7, 4.3.8 |
| 7 | [Read every miss](#7-read-every-miss) | 4.3.8 |
| 8 | [Delete the index and the service, today](#8-delete-the-index-and-the-service-today) | 4.3.11 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of sections 2 to 8 on December 23, 2026, on a Mac, in new labs: the search service without keys, both roles,
> the build, the sixty questions and the two deletes. The cleanup at the end and the steps in the two portals weren't part of it. The
> numbers under "Ours" in section 6 are from our run on December 21, the one in the lesson.

## 1. What it costs

| # | What | Price | When you pay |
|---|---|---|---|
| 1 | The search service, Basic tier | $0.101 an hour: about $2.40 a day, or $74 a month | From creation until you delete it, used or not |
| 2 | The semantic ranker | Free on the plan you choose here | |
| 3 | The sixty questions on the mini | About $0.08 | Once for each run of the test set |
| 4 | The embeddings | Less than a tenth of a cent | When you build, and with each question |

The prices are Microsoft's list prices for East US 2, from December 2026. If you stop halfway, do section 8 first. You can build
everything again in a few minutes.

## 2. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_4_3_rag_app.py`. If it isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then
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

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 4.3 - The Policy App.md` in your fork.

Look at the library first. This part runs on your computer:

```bash
python notebooks/lesson_4_3_rag_app.py chunks
```

It should say 11 pages and 98 chunks. Now set up your lab in Azure. If it's still there from Lab 4.2, with the mini in it, run only
`az login`, skip the setup and deploy commands, and go on with **Ask without the page, then with it** below. Setup can take 15
minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. Deploy the mini:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --query properties.provisioningState --output tsv`.

### Ask without the page, then with it

Before you build anything, see what one page changes. This needs only the mini, and costs less than a cent:

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Models**, in the menu, then
   `gpt-5.4-mini`. Its playground opens.
2. Further down, under **Tools**, **Web search** is already on. Open the menu at the end of its row, and click **Remove**.
   Now the model is on its own.
3. Send this question:

   ```text
   Is the first checked bag free on a Main fare to Paris?
   ```

4. Read the answer. Where could it come from? Not from Nexa Air's policy, because the model has never read it.
5. Start a new chat, with the small bubble at the top right of the chat. Is **Web search** back under **Tools**? Then remove it again.
6. Open `Datasets/documents/policy/baggage-policy.html` in your browser, and copy the section **Checked bags** with its table, down to the
   heading **If your bag is delayed**.
7. Paste it into the message box, put the same question under it, and send it. Read the whole answer. Some begin with "No", and then say
   rightly that the bag is free. What changed?

My answer: ________________________________________________________________

Nobody can paste pages for every question. Your app has to find the right one, and that's what you build now.

## 3. Create the search service and the embedding deployment

You need your `<name>` in every command of this section, and your `projectEndpoint` at its end. If you skipped setup, `az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your
`<name>`, and your endpoint is `https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`.

The embedding deployment costs nothing while it's idle:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name text-embedding-3-small --model-name text-embedding-3-small --model-version 1 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Now the search service, in the same group. **The clock starts here.** Its name must be unique in all of Azure, so take your own `<name>`
with `-search` behind it:

```bash
az search service create -g rg-ai103-lab -n <name>-search -l eastus2 --sku basic --semantic-search free --disable-local-auth true --tags program=AI-103 purpose=lab
```

It can take a few minutes. `--disable-local-auth true` switches the keys off, so only Microsoft Entra ID sign-in works.

The service gives its creator no access to the data in it. You need two roles: one to create the index, one to load documents and search
them. Run these one after the other:

```bash
az role assignment create --assignee $(az ad signed-in-user show --query id --output tsv) --role "Search Service Contributor" --scope $(az search service show -g rg-ai103-lab -n <name>-search --query id --output tsv)
```

```bash
az role assignment create --assignee $(az ad signed-in-user show --query id --output tsv) --role "Search Index Data Contributor" --scope $(az search service show -g rg-ai103-lab -n <name>-search --query id --output tsv)
```

Roles can take up to ten minutes to work. Meanwhile, set the two variables the script reads:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
$env:SEARCH_ENDPOINT = "https://<name>-search.search.windows.net"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
export SEARCH_ENDPOINT="https://<name>-search.search.windows.net"
```

## 4. Build the index

```bash
python notebooks/lesson_4_3_rag_app.py build
```

It creates the index `nexa-policy`, turns each chunk into 1,536 numbers, and uploads both. Ours took 20 seconds, and this is the line you
want to see:

```text
{'chunks': 98, 'uploaded': 98}
```

### Look at your index in the Azure portal

1. Open [portal.azure.com](https://portal.azure.com) and sign in with the same account. On its home page, click **Resource groups**,
   then `rg-ai103-lab`, then your search service, `<name>-search`.
2. In its menu, open **Search management**, click **Indexes**, then `nexa-policy`. Are there 98 documents? To the index, each chunk is
   one.
3. Click **Search explorer**. Open **Query options**: your semantic configuration, `policy`, should be chosen already.
4. Type the question about the first checked bag, and click **Search**. Each result is one chunk, with its score and its text. Which
   section comes first, and does its text answer the question?

Does the page say that you have no access? Then your two roles from section 3 need a few more minutes.

## 5. Ask a question

```bash
python notebooks/lesson_4_3_rag_app.py ask "Is the first checked bag free on a Main fare to Paris?"
```

The answer comes back as JSON. Check three things: `citations` names the sections it used, `retrieved` lists the five that came
back, and `citations_checked` says `true` when every cited section is one of those five. A chunk ID is the page's name and the
section's number: `baggage-policy-02` is the second section of `Datasets/documents/policy/baggage-policy.html`. Open that page.
Does it say what the answer says? Read the whole answer, not only its first word: of our 15 answers to this question, nine began
with "No" and then said, rightly, that the bag is free.

Now ask a question of your own, one you think the policies don't answer. Leave out `$` and double quotes, because the terminal
changes them. What does the app say?

## 6. Run the whole test set

It takes about three minutes. It prints nothing until the end and saves nothing before that, so let it run. When your quota is used up,
the script waits and asks that question twice more. If that isn't enough, see row 8 of section 9:

```bash
python notebooks/lesson_4_3_rag_app.py test-set --save rag_test_set.json
```

The last line is the scorecard. You can type into the fields of the PDF:

| # | Field | What it counts | Ours | Yours |
|---|---|---|---|---|
| 1 | `refused_right` | Silent questions the app refused, of 12 | 10 | ________ |
| 2 | `answered_wrongly` | Silent questions that got an answer anyway | 2 | ________ |
| 3 | `answered` | Answerable questions that got an answer, of 48 | 46 | ________ |
| 4 | `answered_right_doc` | Answerable questions that cite a page the reference names | 45 | ________ |
| 5 | `citations_checked` | Answers that pass the citation check, of 60 | 60 | ________ |

The model can answer differently each time, so yours may be off by one or two. `citations_checked` is different: your code checks
it, so anything under 60 is worth a look. In a second run we got 59 there, and 44 in row 4 of this table, both because of one
answer: row 4 of section 7 shows the reason.

> [!IMPORTANT]
> Keep `rag_test_set.json` in the root of your fork. Lab 4.5 puts it through an evaluation gate.

## 7. Read every miss

This lists the questions that went wrong:

```bash
python -c "import json; [print(r['question_id'], '| has an answer:', r['truth_answerable'], '| app answered:', r['answerable'], '|', r['question']) for r in json.load(open('rag_test_set.json', encoding='utf-8'))['results'] if not r['truth_answerable'] == r['answerable'] or (r['truth_answerable'] and not set(r['truth_docs']) & set(r['cited_docs']))]"
```

For each one, search `rag_test_set.json` for its `question_id`, and read the `answer`, the `citations` and the `retrieved` sections. The
reference answer is in `Datasets/eval_policy_qa.csv`. Then decide what you would fix:

| # | What happened | What you look for | What you fix |
|---|---|---|---|
| 1 | The library has the answer, and its section isn't in `retrieved` | Open the page the reference names, and find the section | Retrieval: the chunks, the fields or the query |
| 2 | The section is in `retrieved`, and the app refused or cited another page | Read that section as the model did. Is it clear enough? | The instructions |
| 3 | The library has no answer, and the app gave one | Read the sections it cites. What did it take for an answer? | The instructions. There was nothing to retrieve |
| 4 | A cited ID stands in brackets, like `[baggage-policy-02]` | Is it in `retrieved` without them? Then only its form is wrong | The instructions, or one line of code |

Don't touch retrieval for the third kind. Even the best search always brings back five sections, because it finds the closest ones and not
the right ones. The app has to say no.

| # | Question ID | Kind (1 to 4) | What I would change |
|---|---|---|---|
| 1 | __________ | ________ | ________________________________ |
| 2 | __________ | ________ | ________________________________ |
| 3 | __________ | ________ | ________________________________ |
| 4 | __________ | ________ | ________________________________ |
| 5 | __________ | ________ | ________________________________ |
| 6 | __________ | ________ | ________________________________ |

Do you want to try one change? Edit one sentence of `INSTRUCTIONS` in the script, and save the new run under another name, for
example `--save rag_test_set_2.json`. It costs another $0.08 or so. If you set up the pipeline in Lab 3.3, don't push this change yet:
it starts all of that pipeline's jobs. Section 8 of Lab 4.5 explains why.

## 8. Delete the index and the service, today

Two later steps can use this search service: section 8 of Lab 4.5, and the policy question in Lab 4.6. Both are optional. If you do one of
them today, keep the service until then. If not, delete it now:

```bash
python notebooks/lesson_4_3_rag_app.py delete
```

That was the index. If the command stopped with an error, go on all the same: the index goes with the service, and only the service costs
money. Now look for the service. This only reads:

```bash
az search service list -g rg-ai103-lab --query "[].id" --output tsv
```

You should see one line, a long ID that ends with your `<name>-search`. Delete the service by this ID, and type `y` when it asks:

```bash
az search service delete --ids "<the long ID>"
```

Then list the services again. This time the command should print nothing. If the line is still there, the service still costs
money: delete it again, with the whole ID.

The mini costs nothing while it's idle, so you can keep the lab for Lab 4.4. Otherwise clean up everything now. Cleanup deletes the whole
group `rg-ai103-lab` without asking, and a search service that's still in it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `No CSV files in`, or a sign-in error | See rows 1, 2 and 4 of section 8 in Lab 4.1 |
| 2 | `IndexError: list index out of range` from `chunks` | The policy pages aren't there. Run `python generate_data.py` in the root of your fork |
| 3 | `KeyError: 'SEARCH_ENDPOINT'` or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | Set both variables again in this terminal window. See section 3 |
| 4 | The search service can't be created in East US 2, for example `InsufficientResourcesAvailable` | The region is full, as it was for us on December 21. Use `-l eastus`. The rest stays the same |
| 5 | `Forbidden` from `build`, `ask` or `test-set` | A search role isn't active yet, or one is missing. Wait up to ten minutes, then try again. This command lists your roles, with the long ID from section 8: `az role assignment list --scope "<the long ID>" --output table` |
| 6 | `NotFoundError` with code 404 | Is a deployment new? Wait five minutes, then try again. If not, check the names: `gpt-5.4-mini` and `text-embedding-3-small` |
| 7 | `AuthenticationError` with code 401, or `PermissionDeniedError` with code 403 | Your **Foundry User** role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 8 | `RateLimitError` with code 429 in the test set | Nothing is saved. Run the deploy command of section 2 again (50 units), wait a minute, and start again |
| 9 | A deployment fails with `InsufficientQuota` | See rows 1 and 2 of section 7 in Lab 2.2. For the embedding model, 20 units are enough |
| 10 | `ServiceRequestError` with `Failed to resolve`, or `APIConnectionError` | An address is wrong, or the connection broke. Check both variables of section 3 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
