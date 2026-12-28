<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 9.2: Four Ways to Ask

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 9.2

Your index finds things. But does it find the right things? Give it vectors, ask it in four ways, and score all four on fifty questions with
known answers. On your Free search service, this lab costs less than a cent. Only the optional part at the end, the vectorizer, needs a service
that costs money by the hour.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 9.1 |
| 2 | [Add the vector field and the semantic configuration](#2-add-the-vector-field-and-the-semantic-configuration) | 9.2.3, 9.2.4 |
| 3 | [Embed the documents](#3-embed-the-documents) | 9.2.3 |
| 4 | [Run the four modes and the filters](#4-run-the-four-modes-and-the-filters) | 9.2.4 |
| 5 | [Score them on the fifty questions](#5-score-them-on-the-fifty-questions) | 9.2.5, 9.2.6 |
| 6 | [Optional: the vectorizer, on a Basic service](#6-optional-the-vectorizer-on-a-basic-service) | 9.2.3, 9.2.4 |
| 7 | [Clean up](#7-clean-up) | 9.2.8, 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the script commands of sections 2, 3, 5 and 6 on December 21, 2026, on a Mac, on services of our own. The numbers under "ours" come from
> those runs. On December 26, we ran sections 2 to 6 again, with the small file of section 4 and the `az` commands of section 6, but on a Basic
> service in place of the Free one. That's the "second run" below. We haven't tried anything here on Windows or Linux.

## 1. Before you start

- The index `nexa-ops` on your Free search service, from Lab 9.1, with all five kinds of content in it.
- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `notebooks/lesson_9_2_search_modes.py` and `notebooks/lesson_9_2_evaluate.py`. Not in your fork yet? Open your fork on GitHub,
  click **Sync fork**, then **Update branch**, and run `git pull`.
- About 45 minutes, and half an hour more for the optional part.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Sign in, and look for your service:

```bash
az login
az search service list -g rg-ai103-lab --query "[].name" --output tsv
```

**Is it gone?** Then you've cleaned up since Lab 9.1. Do sections 1 to 6 of that lab again, but skip `analyze`: `push` takes your saved
`media_run.json`, so you don't pay for the photos, calls and clips again.

**Is your Free service in another group?** Then this list doesn't show it, but it's still there. In the first command with `admin-key` below, put
its group in the place of `rg-ai103-lab`.

This lab needs a model that turns text into numbers. If you still have its deployment from an earlier lab, skip this. Your `<name>` is what
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name text-embedding-3-small --model-name text-embedding-3-small --model-version 1 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Set the three variables in this terminal window. `<your-search-service>` is the name of your Free service. The key goes from Azure straight into
the variable. Don't write it into a file:

**Windows**

```powershell
$env:SEARCH_ENDPOINT = "https://<your-search-service>.search.windows.net"
$env:SEARCH_ADMIN_KEY = "$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
$env:OPENAI_ENDPOINT = "https://<name>.openai.azure.com"
```

**Mac and Linux**

```bash
export SEARCH_ENDPOINT="https://<your-search-service>.search.windows.net"
export SEARCH_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
export OPENAI_ENDPOINT="https://<name>.openai.azure.com"
```

What it costs, in US dollars. We read these prices on Azure's price list for East US 2 on December 23, 2026. Today's are on the pricing pages
for [Azure AI Search](https://azure.microsoft.com/pricing/details/search/) and
[Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/):

| # | What | Price | In this lab |
|---|---|---|---|
| 1 | The Free search service, with the semantic ranker on its free plan | Nothing | Nothing |
| 2 | Embeddings | About $0.02 for a million tokens | 42,000 tokens for the documents: less than a tenth of a cent |
| 3 | One answer from the mini, section 5 | $0.825 for a million tokens in, $4.95 out | Less than a tenth of a cent |
| 4 | **Section 6 only, optional:** a Basic search service | **$0.101 an hour, used or not** | About $0.10, if you delete it within the hour |

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of section 4, from
`Resources/Lab 9.2 - Four Ways to Ask.md` in your fork.

## 2. Add the vector field and the semantic configuration

Read `VECTOR_FIELD`, `ALGORITHMS` and `SEMANTIC` in `notebooks/lesson_9_2_search_modes.py`. Then add them to the index you have:

```bash
python notebooks/lesson_9_2_search_modes.py vectors
```

You want to see this line:

```text
nexa-ops: 7 -> 8 fields, profile vec-profile, semantic config ops-semantic
```

The semantic configuration names two fields of your index. Which two, and which of them gives the ranker real sentences to read?

My answer: ________________________________________________________________

## 3. Embed the documents

The new field is still empty. This reads every document's title and text, has the model turn them into 1,536 numbers, and merges the numbers in:

```bash
python notebooks/lesson_9_2_search_modes.py embed --save embed_run.json
python -c "import json; r = json.load(open('embed_run.json', encoding='utf-8')); print(r['documents'], 'documents |', r['tokens'], 'tokens |', r['embed_seconds'], 'seconds')"
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | Documents | 152 | ________ |
| 2 | Tokens | 41,990 | ________ |
| 3 | Seconds | 174, on a smaller deployment than yours | ________ |

The numbers are now in `embeddings_cache.json`, too. Section 6 uses that file again. It's a few megabytes, and Git leaves it out of your commits.

### Look at it in the Azure portal

1. On the home page of the [Azure portal](https://portal.azure.com), click **Resource groups**, then `rg-ai103-lab`, then your search service. In the
   menu, open **Search management**, and click **Indexes**, then `nexa-ops`.
2. Click the tab **Fields**, and find `content_vector`, further down. How many dimensions does it have? ________
3. Click the tab **Vector profiles**, and open `vec-profile`. Is there a vectorizer? ________

## 4. Run the four modes and the filters

### First in the Azure portal

1. On the page of `nexa-ops`, click the tab **Search explorer**, then **Query options**, and switch the **Semantic ranker** off. Since section 2, it's
   on by itself. Close the options again.
2. Click **View**, then **JSON view**. Clear the box, paste this keyword query, and click **Search**:

   ```json
   {
     "search": "damaged bag photo requirements",
     "select": "title, source_type",
     "top": 5
   }
   ```

3. Now the same question with the semantic ranker. Add these lines right under the `{`, and search again:

   ```json
     "queryType": "semantic",
     "semanticConfiguration": "ops-semantic",
     "captions": "extractive",
   ```

4. Now there's a `@search.score` and a `@search.rerankerScore`. Which one sets the order? ________________
5. Read the caption of the first result. Does it answer the question? ________

### All four ways, in code

Without a vectorizer, that page can't search by vectors. Your code can. Save this as `notebooks/my_four_ways.py`:

```python
"""Lab 9.2: one question in four ways, then a filter before and after the search."""
import sys

import lesson_9_2_search_modes as lab

question = sys.argv[1]
modes = {"keyword": lab.keyword, "vector": lab.vector,
         "hybrid": lab.hybrid, "semantic": lab.semantic}

for name, mode in modes.items():
    found, ms = lab.ask(mode(question))
    print(f"\n{name}, {ms:.0f} ms")
    for hit in found["value"]:
        caption = (hit.get("@search.captions") or [{}])[0].get("text") or ""
        print("  ", hit["title"], "|", " ".join(caption.split())[:80])

for when in ("preFilter", "postFilter"):
    found, _ = lab.ask(lab.filters(question, "source_type eq 'call'", when))
    print(f"\n{when}, calls only:", [hit["title"] for hit in found["value"]])
```

The lesson's question comes first. Its best document is `MX-046`:

```bash
python notebooks/my_four_ways.py "damaged bag photo requirements"
```

| # | Mode | Where `MX-046` is, ours | Yours |
|---|---|---|---|
| 1 | keyword | First | ________________ |
| 2 | vector | Not among the five. In a second run, first | ________________ |
| 3 | hybrid | First | ________________ |
| 4 | semantic | First | ________________ |

Why can the vector mode miss it? The search walks a graph, and the graph of our first index had no way to `MX-046`. An exact search puts it first.
So your row 2 can say either.

Only the semantic mode prints a caption behind the title. Now the filters. Read the last two lines this time:

```bash
python notebooks/my_four_ways.py "baggage belt"
```

| # | What to count | Ours | Yours |
|---|---|---|---|
| 1 | Calls with `preFilter` | 5 | ________ |
| 2 | Calls with `postFilter` | 0, and 3 in a second run | ________ |

Then ask a question of your own, in words that aren't in the documents: "moving walkway for suitcases", for example. Which mode copes best?

My question, and the best mode: ________________________________________________________________

## 5. Score them on the fifty questions

One question proves nothing. This asks all fifty in all four modes, and compares the first five results with the labels in
`Datasets/search_relevance_labels.csv`. It took us about ten minutes, and prints nothing until the end:

```bash
python notebooks/lesson_9_2_evaluate.py --save eval_run.json
```

| # | Mode | Recall at five, ours | Yours | nDCG at five, ours | Yours |
|---|---|---|---|---|---|
| 1 | keyword | 0.398 | ________ | 0.554 | ________ |
| 2 | vector | 0.431 | ________ | 0.551 | ________ |
| 3 | hybrid | 0.444 | ________ | 0.570 | ________ |
| 4 | semantic | 0.389 | ________ | 0.548 | ________ |

Small gaps are normal, because the photos and calls in your index have other words than ours. This prints the questions where keyword
and hybrid both had the best document in their first five and vector didn't, and the usual time of each mode in milliseconds. If the list is
empty, `[]`, there was no such question. In our first run, there was one, in the second none:

```bash
python -c "import json; r = json.load(open('eval_run.json', encoding='utf-8')); print([e['query'] for e in r['keyword_wins']['examples']], r['latency_ms'])"
```

The control center asks you for one mode, for all its questions. Which one do you pick, and which of your numbers is the reason?

My answer: ________________________________________________________________

> [!IMPORTANT]
> Keep `eval_run.json` in the root of your fork. Section 6 needs it, and Lab 9.3 finds out why some questions got no good answer from any mode.

**One grounded answer.** With the mini from Lab 9.1, you can also hand the first five passages to a model, as in the lesson:

```bash
python notebooks/lesson_9_2_search_modes.py ground --question "baggage belt start up check emergency stop" --save ground_run.json
python -c "import json; r = json.load(open('ground_run.json', encoding='utf-8')); print(r['answer'], '| sources:', [s['id'] for s in r['sources']])"
```

Does it cite a source in square brackets, and is that source on the list?

My answer: ________________________________________________________________

## 6. Optional: the vectorizer, on a Basic service

So far, your code embeds each question. With a vectorizer, the index does it. For that, the search service signs in to your model with an identity
of its own, and a Free service has none.

> [!IMPORTANT]
> **This is the part that costs money by the hour.** Start only when you have half an hour, and do this section to its end, the delete included.
> Lab 9.3 needs the same service. If you do both on one day, you pay for it once.

Take your `<name>` with `-basic` behind it. That's `<your-basic-search-service>`. **The clock starts with this command**, at $0.101 an hour:

```bash
az search service create -g rg-ai103-lab -n <your-basic-search-service> -l eastus2 --sku basic --semantic-search free --identity-type SystemAssigned --tags program=AI-103 purpose=lab
```

It can take ten minutes. Then let its identity use your model:

```bash
az role assignment create --assignee-object-id $(az search service show -g rg-ai103-lab -n <your-basic-search-service> --query identity.principalId --output tsv) --assignee-principal-type ServicePrincipal --role "Cognitive Services OpenAI User" --scope $(az cognitiveservices account show -g rg-ai103-lab -n <name> --query id --output tsv)
```

The role can take up to ten minutes to work. Meanwhile, set the two variables for the new service, in the same window as before:

**Windows**

```powershell
$env:TARGET_ENDPOINT = "https://<your-basic-search-service>.search.windows.net"
$env:TARGET_ADMIN_KEY = "$(az search admin-key show -g rg-ai103-lab --service-name <your-basic-search-service> --query primaryKey --output tsv)"
```

**Mac and Linux**

```bash
export TARGET_ENDPOINT="https://<your-basic-search-service>.search.windows.net"
export TARGET_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-basic-search-service> --query primaryKey --output tsv)"
```

Read `VECTORIZER` in the script: there's no key in it. `copy` creates the same index over there, with the vectorizer, and fills it from your Free
service. Then the fifty questions go to it as plain text:

```bash
python notebooks/lesson_9_2_search_modes.py copy
python notebooks/lesson_9_2_evaluate.py --compare-vectorizer eval_run.json --save vectorizer_run.json
```

`same_top5` counts the questions with the same first five as your own vectors gave you. Ours: 44 of 50, and all 50 in a second run. Yours: ________

**Now delete the service**, unless you do Lab 9.3 today.

This only reads. It prints the long ID of every Basic service in your group:

```bash
az search service list -g rg-ai103-lab --query "[?sku.name=='basic'].id" --output tsv
```

You should see one line that ends with your `<your-basic-search-service>`. Delete the service by this ID, and type `y` when it asks:

```bash
az search service delete --ids "<the long ID>"
```

Then list again. This time the command should print nothing. If the line is still there, the service still costs money: delete it again, with
the whole ID. Your Free service isn't in this list, and it stays.

## 7. Clean up

**Are you going on with Lab 9.3 in the next days?** Then keep the Free service, the storage account and the deployments. None of them costs money
by the hour. Only a Basic service does, so make sure that yours is gone.

**Otherwise clean up now.** Cleanup deletes the whole group `rg-ai103-lab` without asking, with everything that's still in it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, or a sign-in error | See rows 1 and 4 of section 8 in Lab 4.1 |
| 2 | `KeyError` with `SEARCH_ENDPOINT`, `SEARCH_ADMIN_KEY`, `OPENAI_ENDPOINT` or `TARGET_ENDPOINT` | The variable isn't set in this terminal window. See sections 1 and 6 |
| 3 | `GET /indexes/nexa-ops: 404` | The index isn't on this service. Check `SEARCH_ENDPOINT`. If you've cleaned up since Lab 9.1, see section 1 |
| 4 | `401` or `403` with `/indexes/` in the line | The admin key is missing, or it belongs to another service. Set both search variables again |
| 5 | `HTTPError: 401` or `403` with `openai` in the address | Your **Foundry User** role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 6 | `HTTPError: 404` with `openai` in the address | The deployment isn't there, or it's new. Check the names `text-embedding-3-small` and `gpt-5.4-mini`, and wait five minutes |
| 7 | An error that names the semantic ranker | Microsoft's pages don't agree on whether a Free service has it. Ours did, on December 21. If yours refuses, do section 6 only up to and including the `copy` command, with the `SEARCH_` variables still on your Free service. Then set the two `SEARCH_` variables to your Basic service, and go on there with the command that was refused, up to the end of section 5. That writes `eval_run.json`. After that, run the `--compare-vectorizer` command, and delete the Basic service as section 6 says |
| 8 | `IndexError: list index out of range` from `lesson_9_2_evaluate.py` or `my_four_ways.py` | The index is empty, or you gave `my_four_ways.py` no question in quotes |
| 9 | `TypeError: 'NoneType' object is not subscriptable` from `ground` | You left out `--question`. Without it, the script looks for a question that your scores don't name |
| 10 | `FileNotFoundError` with `embeddings_cache.json` from `copy` | Run section 3 first, in the root of your fork |
| 11 | `KeyError` with a long ID from `copy` | The index has documents without a vector. Run section 3 again |
| 12 | `400` from `--compare-vectorizer` | The role of the Basic service isn't active yet. Wait up to ten minutes, and run it again |
| 13 | The Basic service can't be created in East US 2, for example `InsufficientResourcesAvailable` | The region is full. Use `-l eastus`. The rest stays the same |
| 14 | A deployment, setup or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 and 2 of section 7 in Lab 2.2 |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
