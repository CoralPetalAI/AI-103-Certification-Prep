<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 9.4: Two Tools and a Workflow

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 9.4

Your index finds documents. Now put it to work: as a search tool of an agent, behind a knowledge base that agents reach through MCP, and as a
fixed step of a workflow. The same five questions go both ways, so you can compare. This lab costs less than five cents, plus about ten cents
for each hour that a Basic search service is running.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 9.1, 9.3 |
| 2 | [Build the agents' index](#2-build-the-agents-index) | 9.4.4 |
| 3 | [Give an agent the search tool](#3-give-an-agent-the-search-tool) | 9.4.4 |
| 4 | [Build the knowledge base, connect it through MCP](#4-build-the-knowledge-base-connect-it-through-mcp) | 9.4.5 |
| 5 | [Compare the two ways](#5-compare-the-two-ways) | 9.4.5 |
| 6 | [Run the workflow](#6-run-the-workflow) | 9.4.6 |
| 7 | [Clean up](#7-clean-up) | 9.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of sections 2 to 6 on December 21, 2026, on a Mac, in a project of our own, once each. The numbers under "ours" come from that run. The
> connection files of this lab hold the same settings as ours. On December 26, we ran sections 2 to 7 again, with these files and the cleanup of
> your own things, but on a Basic service in place of the Free one. That's the "second run" below. We tried the commands on a Mac only, not on
> Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- **From Lab 9.1:** the index `nexa-ops` with its 152 documents, on your Free search service.
- **From Lab 9.3:** the index `nexa-mx-chunks` with the chunks of the maintenance documents, on your Basic search service. You need it for
  section 2 only.
- The scripts `notebooks/lesson_9_4_retrieval_tools.py` and `notebooks/lesson_9_4_ops_workflow.py`, and two templates in `deploy/`:
  `ops_search_connection.json` and `ops_kb_connection.json`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
  **Update branch**, and run `git pull`.
- About an hour, setup not counted.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Which search services do you have? This prints their names, their groups and their tiers:

```bash
az login
az resource list --resource-type Microsoft.Search/searchServices --query "[].{name:name, group:resourceGroup, tier:sku.name}" --output table
```

| # | What's missing | What to do |
|---|---|---|
| 1 | Nothing: you see a Free and a Basic service | Go on |
| 2 | The Basic service, or its index `nexa-mx-chunks` | Do the rest of this section first. Then open a second terminal window for Lab 9.3, because it points the same two variables to the Basic service. In that window, do its section 1, its section 3, `create` and `status` from section 5, and the tags of section 6. **The Basic service costs money every hour from then on.** Come back to your first window for section 2 |
| 3 | The Free service, or its index `nexa-ops` | Do this before row 2. If your whole lab is gone, set it up first, as shown below. Then create both again with Lab 9.1: sections 2 to 4, then the `push` of your saved `media_run.json` from section 5. With that file, you don't pay for the photos, calls and clips twice |

If both of your indexes are on one Basic service, that works too: use its name in place of both names, and keep it until section 7.

Is your lab in Azure still there, with the mini? Then go to the variables. If not, set it up. It can take 15 minutes or more when Azure is
slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Deploy the mini, because both agents and the workflow run on it:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show --deployment-name gpt-5.4-mini -g rg-ai103-lab -n <name> --query properties.provisioningState --output tsv`.

Now the variables, all in this terminal window. `<your-search-service>` is your Free one. If the list above
shows it in another group, put that group in the place of `rg-ai103-lab` in every command with `<your-search-service>` in it. The two keys come
straight from Azure, so you never have to type or save one:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
$env:SEARCH_ENDPOINT = "https://<your-search-service>.search.windows.net"
$env:SEARCH_ADMIN_KEY = az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv
$env:SEARCH_QUERY_KEY = az search query-key list -g rg-ai103-lab --service-name <your-search-service> --query "[0].key" --output tsv
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
export SEARCH_ENDPOINT="https://<your-search-service>.search.windows.net"
export SEARCH_ADMIN_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv)"
export SEARCH_QUERY_KEY="$(az search query-key list -g rg-ai103-lab --service-name <your-search-service> --query "[0].key" --output tsv)"
```

The admin key can change and delete everything in the service. The query key can only search.

**What it costs, before your first paid call.** The answers of this lab took us about 31,000 tokens. The mini costs $0.825 for
a million tokens in and $4.95 for a million out, so that's less than five cents. A Free search service costs nothing, and its semantic ranker
runs on a free monthly allowance. A Basic service costs $0.101 an hour, used or not. Those are the prices for East US 2 in Azure's public price
list ([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026.

## 2. Build the agents' index

The agents get one index of their own, `l94-ops`, on the Free service. It takes the maintenance chunks of Lab 9.3 from the Basic service, and
everything else from `nexa-ops`. Tell the script where the chunks are:

**Windows**

```powershell
$env:CHUNKS_ENDPOINT = "https://<your-basic-search-service>.search.windows.net"
$env:CHUNKS_KEY = az search admin-key show -g rg-ai103-lab --service-name <your-basic-search-service> --query primaryKey --output tsv
```

**Mac and Linux**

```bash
export CHUNKS_ENDPOINT="https://<your-basic-search-service>.search.windows.net"
export CHUNKS_KEY="$(az search admin-key show -g rg-ai103-lab --service-name <your-basic-search-service> --query primaryKey --output tsv)"
```

```bash
python notebooks/lesson_9_4_retrieval_tools.py index --save tool_run.json
```

This is the line we got. Yours can differ by a few, because the service decides how it cuts the clips and reads the scans:

```text
l94-ops: 212 documents {'maintenance': 120, 'policy': 36, 'photo': 40, 'call': 10, 'clip': 6}
```

**Delete the Basic service now**, unless you still need it for Lab 9.3 today, or `nexa-ops` is on it too. This lab doesn't read it again, and it
costs money until it's gone. As in Lab 9.3, this prints its long ID:

```bash
az search service list -g rg-ai103-lab --query "[?sku.name=='basic'].id" --output tsv
```

You should see one line that ends with your `<your-basic-search-service>`. Delete the service by this ID, and type `y` when it asks:

```bash
az search service delete --ids "<the long ID>"
```

Then list again. This time the command should print nothing. If the line is still there, delete the service again, with the whole ID.

## 3. Give an agent the search tool

### 3.1 Make the connection

The agent runs in your Foundry project, and it reaches your search service through a project connection. Your admin key goes into that
connection. Copy both templates of this lab into a folder **outside** your fork, so that the key never lands on GitHub:

```bash
mkdir ../nexa-air-search
cp deploy/ops_search_connection.json ../nexa-air-search
cp deploy/ops_kb_connection.json ../nexa-air-search
```

Open both copies in your editor. Put the name of your service in place of `<your-search-service>`, and your key in place of `<your admin key>`. In
the second file, leave everything after `.search.windows.net` as it is. This prints the key:

```bash
az search admin-key show -g rg-ai103-lab --service-name <your-search-service> --query primaryKey --output tsv
```

Hand the first file to your project. Put the `name` from setup in place of `<name>`, and leave `{subscriptionId}` as it is:

```bash
az rest --method put --url "/subscriptions/{subscriptionId}/resourceGroups/rg-ai103-lab/providers/Microsoft.CognitiveServices/accounts/<name>/projects/nexa-air-lab/connections/l94-search?api-version=2025-10-01-preview" --body "@../nexa-air-search/ops_search_connection.json" --output none
```

Everyone who can use the project can use this connection. That's why Microsoft recommends the project's managed identity instead, without a key.
Section 8 of Lab 5.3 shows that way.

### 3.2 Look at the tool, then ask

Open `notebooks/lesson_9_4_retrieval_tools.py` and find `def search_tool`. Which line keeps phone calls and clips away from this agent?

My answer: ________________________________________________________________

Now ask the five questions. They're every tenth question of the fifty with known best documents, in `Datasets/search_relevance_labels.csv`:

```bash
python notebooks/lesson_9_4_retrieval_tools.py tool --save tool_run.json
```

It makes the agent `l94-mx-search-agent`, and prints a line for each question: the documents that the agent cited, the best one, and the time.
Ours cited the best document five times out of five.

**The same agent in the Foundry portal.** Your command made it, so now you can look at it and ask it something yourself:

1. On the home page of your project in the [Foundry portal](https://ai.azure.com), click **Agents**, then `l94-mx-search-agent`.
2. Under **Tools**, find **Azure AI Search**. The page may also call it **Foundry IQ**, Microsoft's new name for the service. You don't see a
   connection and an index there? Then open the tool. Which index does it use? ________________
3. At the top right of the chat, open **Metrics**, and clear every evaluator. They're on by default, and their scores cost tokens.
4. Ask in the chat: `lavatory restock every turn`. One question costs a fraction of a cent.
5. Which document does the answer name as its source? ________________ Look for it in `Datasets/documents/maintenance/`.
   Is it a scanned page? ________

### 3.3 Check one citation

Read the answer to the fourth question, and what it cites:

```bash
python -c "import json; r = json.load(open('tool_run.json', encoding='utf-8'))['runs'][3]; print(r['question']); print(r['answer']); print(r['cited_docs'])"
```

Open the page that it cites, in `Datasets/documents/maintenance/`, and compare it with the answer, word by word. In both of our runs, the answer had
one word wrong, because OCR had misread the page.

| # | Check | Yours |
|---|---|---|
| 1 | Documents cited, of five best ones | ________ |
| 2 | A word in the answer that isn't on the page | ________________________________ |

## 4. Build the knowledge base, connect it through MCP

### 4.1 The knowledge source and the knowledge base

```bash
python notebooks/lesson_9_4_retrieval_tools.py kb
```

The knowledge source `l94-ops-ks` wraps the index `l94-ops`, with the same filter as your tool. The knowledge base `l94-ops-kb` sits on top of
it. Look at both in the script, `KNOWLEDGE_SOURCE` and `KNOWLEDGE_BASE`. `baseFilter` is a preview setting, so it can still change. Both portals have
pages for knowledge sources and knowledge bases, too. They're still in preview, so this lab uses the script.

### 4.2 One call, without an agent

Send one question through the knowledge base itself. The query key is enough for it, and the script takes that one when it's set:

```bash
python notebooks/lesson_9_4_retrieval_tools.py retrieve --save kb_run.json
```

We got one reference back, `MX-012.png`, a scanned page. There's no answer in the result: writing it is the agent's job. This prints what came
back, with the path of each source and its reranker score:

```bash
python -c "import json; [print(r['title'], r['source_path'], r['rerankerScore']) for r in json.load(open('kb_run.json', encoding='utf-8'))['one']['references']]"
```

### 4.3 Connect it, and ask

Every knowledge base is an MCP server too, with one tool. Your project reaches it through a second connection, the other file in your folder:

```bash
az rest --method put --url "/subscriptions/{subscriptionId}/resourceGroups/rg-ai103-lab/providers/Microsoft.CognitiveServices/accounts/<name>/projects/nexa-air-lab/connections/l94-kb-mcp?api-version=2025-10-01-preview" --body "@../nexa-air-search/ops_kb_connection.json" --output none
```

Check both. You should see `l94-search` and `l94-kb-mcp`, each with the address of your service:

```bash
az cognitiveservices account project connection list -g rg-ai103-lab -n <name> --project-name nexa-air-lab --query "[].{name:name, target:properties.target}" --output table
```

Then the same five questions, to a second agent, `l94-mx-kb-agent`:

```bash
python notebooks/lesson_9_4_retrieval_tools.py kb-agent --save kb_run.json
```

## 5. Compare the two ways

This prints both runs side by side, first the search tool, then the knowledge base: documents cited, seconds, tokens.

```bash
python -c "import json; r = lambda f: json.load(open(f, encoding='utf-8')); t = r('tool_run.json')['runs']; k = r('kb_run.json')['compare']; [print(a['id'], a['cited_docs'], a['seconds'], a['tokens'], '|', b['cited_docs'], b['seconds'], b['tokens']) for a, b in zip(t, k)]"
```

| # | Question | Search tool, tokens, ours | Yours | Knowledge base, tokens, ours | Yours |
|---|---|---|---|---|---|
| 1 | RQ-10 | 1,357 | ________ | 6,601 | ________ |
| 2 | RQ-20 | 1,332 | ________ | 8,062 | ________ |
| 3 | RQ-30 | 1,364 | ________ | 1,638 | ________ |
| 4 | RQ-40 | 1,373 | ________ | 5,886 | ________ |
| 5 | RQ-50 | 1,370 | ________ | 1,258 | ________ |

Both agents answered most questions in two to three seconds. That's one run of five questions, so gaps can be chance: in a second run, the
knowledge base took 1,932 tokens for the first question. Did your two agents cite the same documents? Where they didn't, does the answer need the
extra one?

My answer: ________________________________________________________________

## 6. Run the workflow

In the workflow, no model decides whether to search. Your code retrieves, checks the sources, and only then lets the model write:

```bash
python notebooks/lesson_9_4_ops_workflow.py --save workflow_run.json
```

It sends two questions through the same steps. The first one is in your library: `baggage belt start up check emergency stop`. The second one
isn't: `how do we test the cockpit voice recorder`. The command prints the steps that each one took, and its output. This prints what the check
saw, with the reranker score of each result:

```bash
python -c "import json; w = json.load(open('workflow_run.json', encoding='utf-8')); [print(n, s) for n, r in w.items() for s in r['steps'][1:3]]"
```

| # | Look at | Ours | Yours |
|---|---|---|---|
| 1 | First question: results kept, and dropped | 4 and 1. A clip, and in a second run a maintenance page | ________ |
| 2 | First question: the source that the answer cites | MX-041. In a second run, MX-021 too | ________ |
| 3 | Second question: results that came back | 5 | ________ |
| 4 | Second question: the best score | 1.71 | ________ |
| 5 | Second question: who gets it | a person | ________ |

A search always finds something. The bar in this workflow, `MIN_RERANKER`, is 2 on a scale from 0 to 4. What would happen to the second question if
you set it to 1.5?

My answer: ________________________________________________________________

## 7. Clean up

**Step 1, this lab's own things.** One command removes the two agents, the knowledge base, the knowledge source and the index `l94-ops`:

```bash
python notebooks/lesson_9_4_retrieval_tools.py cleanup
```

**Step 2, the two connections.** They hold your admin key, and the command doesn't know them:

```bash
az cognitiveservices account project connection delete -g rg-ai103-lab -n <name> --project-name nexa-air-lab --connection-name l94-search
az cognitiveservices account project connection delete -g rg-ai103-lab -n <name> --project-name nexa-air-lab --connection-name l94-kb-mcp
```

Then delete the folder `nexa-air-search`, next to your fork, by hand: your key is still in both files.

**Step 3, check.** The first command should print no `l94-ops` anymore, and the second one no Basic service that you don't need today:

```bash
python -c "import os, requests; print([i['name'] for i in requests.get(os.environ['SEARCH_ENDPOINT'] + '/indexes?api-version=2026-10-01', headers={'api-key': os.environ['SEARCH_ADMIN_KEY']}).json()['value']])"
az resource list --resource-type Microsoft.Search/searchServices --query "[].{name:name, group:resourceGroup, tier:sku.name}" --output table
```

Is there still a Basic service that you don't need today? Delete it as in section 2.

**Step 4, your lab.** Lab 9.6 puts new documents into `nexa-ops`. So keep your Free search service, which costs nothing, and your
`media_run.json`. Are you doing Lab 9.5 today? Then keep the lab and its mini too: they cost nothing while they're idle.

Otherwise clean up now. **Cleanup deletes the whole group `rg-ai103-lab` without asking.** If your Free search service is in that group, it goes
too, and Lab 9.6 tells you how to get `nexa-ops` back. Wait for the last line, `nothing left from the labs`:

```bash
python labs/lab_env.py cleanup
```

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 4 of section 8 in Lab 4.1 |
| 2 | `KeyError` with `SEARCH_ENDPOINT`, `SEARCH_ADMIN_KEY` or `SEARCH_QUERY_KEY` | The variables live in one terminal window. Set them again in this one |
| 3 | `/indexes/nexa-mx-chunks/docs/search: 404` or `/indexes/nexa-ops/docs/search: 404` | That index isn't on the service you named. Check the two endpoints, then the table in section 1 |
| 4 | `401` or `403` from a search address | The key belongs to another service, or it's empty. `python -c "import os; print(len(os.environ['SEARCH_ADMIN_KEY']))"` prints its length: more than 30, or something went wrong |
| 5 | `PUT /indexes/l94-ops:` with a word on a quota or a limit | A Free service holds three indexes. Delete one that you don't need anymore, in the Azure portal, on the page of your search service, under **Indexes** |
| 6 | `ResourceNotFoundError` from `tool` or `kb-agent` | The connection isn't in your project, or it has another name. List them, as in 4.3 |
| 7 | `tool` or `kb-agent` stops with an error about access, or the answers cite nothing | The key or the address in your connection file is wrong. Correct the file, and send it again |
| 8 | `/knowledgebases/l94-ops-kb/retrieve: 404` | The knowledge base isn't there. Run `kb` first |
| 9 | An error about the semantic ranker's free quota | The free monthly allowance of your service is used up. It starts again next month |
| 10 | `404` from the model, or `429` | Is the mini called `gpt-5.4-mini`? Wait five minutes when it's new, one minute for a 429, and run the command again |
| 11 | Setup, the mini's deployment or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 to 3 of section 7 in Lab 2.2 |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
