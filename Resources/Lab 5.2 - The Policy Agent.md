<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 5.2: The Policy Agent

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 5.2

Give the disruption agent Nexa Air's policies, and hold two chats with it. Then ask it something the policies don't cover, and see if
it says so. Our run cost less than three cents of tokens, and you do two to four. The searches and the messages in the portal cost a few
cents more.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Build the store](#2-build-the-store) | 5.2.3 |
| 3 | [Run both chats](#3-run-both-chats) | 5.2.5, 5.2.6 |
| 4 | [Ask something the policies don't cover](#4-ask-something-the-policies-dont-cover) | 5.2.4 |
| 5 | [Delete the store](#5-delete-the-store) | 5.2.3 |
| 6 | [Clean up](#6-clean-up) | 1.4.8 |
| 7 | [If something goes wrong](#7-if-something-goes-wrong) | Any time |

> [!NOTE]
> We built the store and ran both chats with this script on December 19, 2026, on a Mac, in a project of our own. On December 23, we
> asked the agent the question of section 4 too. The steps in the portal weren't part of those runs, and we haven't run anything on
> Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_5_2_policy_agent.py`, and the files of Labs 4.3, 4.4 and 5.1 that it loads. Not in your fork yet? Open your
  fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.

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

Now the booking API, which the agent's functions need. Is it still running from Lab 5.1? Then you're ready.

Open a **second terminal window** in the root of your fork, switch your environment on there too, and start the API:

```bash
python -m nexa_air_api
```

It prints nothing, and that's right: from now on, this window belongs to the API. `Ctrl+C` stops it. Leave it open, and do the rest of
the lab in your first window.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 5.2 - The Policy Agent.md` in your fork.

## 2. Build the store

### In the Foundry portal

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Agents**, then
   `nexa-disruption-agent`. Isn't it there anymore? Then make it again first: section 4 of Lab 5.1, up to its second heading, **With the
   script**.
2. Under **Tools**, click **Upload files**, the button beside **Add**. The window **Attach files** opens. Leave **Index option** on
   **Create a new index**. The portal makes a vector store for it, and **Vector index name** is that store's name. Write it down now,
   because you look for it again in section 5: ________________________________.
3. Click **browse for files**, and pick these eleven files from `Datasets/documents/policy` in your fork. Leave out
   `help-center-faq-2025.html`, because it's old, and the folder `fare-policy-2027-05`:

   | # | File | # | File |
   |---|---|---|---|
   | 1 | `baggage-policy.html` | 7 | `passenger-rights-eu261.html` |
   | 2 | `compensation-goodwill-policy.html` | 8 | `passenger-rights-uk261.html` |
   | 3 | `conditions-of-carriage-summary.html` | 9 | `passenger-rights-us-dot.html` |
   | 4 | `disruption-rebooking-policy.html` | 10 | `refund-policy-2026.html` |
   | 5 | `fare-brands-guide.html` | 11 | `special-assistance-guide.html` |
   | 6 | `nexamiles-guide.html` | | |

4. They go up at once. Wait until each one shows **Success**. The list shows only ten at a time, so the last one is on its second page.
   Then click **Attach**.
5. **File search** is now under **Tools**. Click **Save**.
6. At the top right of the chat, open **Metrics**, and clear every evaluator. They're on by default, and their scores cost
   tokens.
7. Send this message:

   ```text
   What does your policy say about refunds when you cancel my flight and I don't travel? I only want to know the policy.
   ```

   Does the agent ask for a booking all the same? Then start a new chat, and send it again.
8. Find the source of its answer. Which page is it? Open that page in `Datasets/documents/policy`, and find the sentence behind the
   answer.

The page is ________________________________.

### With the script

The script makes a store of its own, so for a while you have two. This uploads the eleven current pages of the policy library, without
the old FAQ. Run it once: `store.json` remembers only the last store the script built. It can take a minute or two.

```bash
python notebooks/lesson_5_2_policy_agent.py build-store --save store.json
```

```text
vector store nexa-policy-library: 11 files, completed
```

From now on, file search has its own charges, on top of the tokens. A thousand searches cost up to $2.75, so one costs less than a
third of a cent. The storage costs $0.11 a day for each gigabyte, but the first gigabyte is free, and our store holds only 84 KB. We
read these prices on December 23, 2026. Azure's pricing page for Azure OpenAI shows $2.50 for a thousand searches, and Azure's price
list has $2.75 for a data zone deployment like yours.

You wrote no code that cuts the pages, embeds them or searches them. In Lab 4.3 you did all three. What did you give up for that?

I gave up ________________________________________________________________.

## 3. Run both chats

First a chat with three messages, then a second chat with one. They're in the script, in `CHAT` and `NEW_CHAT`:

```bash
python notebooks/lesson_5_2_policy_agent.py run --store store.json --save policy_run.json
```

The first line says `6 tools`, or `7 tools` if you left `find_flights` in Lab 5.1's script. Under each message you see the tools the
agent used, and its reply. This prints the counts, one line for each message: trips, tokens in, searches, functions, cited pages:

```bash
python -c "import json; run = json.load(open('policy_run.json', encoding='utf-8')); [print(t['rounds'], t['input_tokens'], len(t['file_searches']), [c['function'] for c in t['calls']], sorted({c['filename'] for c in t['citations']})) for t in run['chat']['turns'] + run['new_chat']['turns']]"
```

You can type into the fields of the PDF:

| # | Message | Tokens in, ours | Tokens in, yours | Tools the agent used, yours |
|---|---|---|---|---|
| 1 | "Can you get me to Columbus?" | 7,046 | ________ | ________________________________ |
| 2 | "Do I get my money back?" | 7,133 | ________ | ________________________________ |
| 3 | "OK, the second one then." | 13,987 | ________ | ________________________________ |
| 4 | The new chat | 2,135 | ________ | ________________________________ |

The model writes its own replies and its own search queries, so yours will differ. Now look closer:

- **The policy answer.** Which pages does it cite? Open one of them in `Datasets/documents/policy`, and find the sentence behind the answer. The
  names are the same, but your files end in `.html` and `.pdf`.
- **The choice.** The third message names no flight and no booking. Open `policy_run.json`, find `request_approval`, and read its
  `arguments`. Where did the agent get them from?
- **The new chat.** What does the agent still know there?

The sentence behind the answer, or its first words: ________________________________________________________________________________________________________________________

### One chat, and a new one, in the portal

1. On the home page, click **Agents**, then `nexa-disruption-agent`. At the top right of the chat, open **Metrics** again, and clear
   every evaluator that's still checked. Then send this message:

   ```text
   I'd like seat 14C.
   ```

2. In the same chat, ask: `Which seat did I ask for?`
3. Start a new chat with the small bubble at the top right of the chat, and ask the same question.

If the agent asks for a function here, nothing answers it. Start a new chat, and try again.

In the new chat, it knows ________________________________________________.

## 4. Ask something the policies don't cover

A traveler with an allergy asks about peanuts. That question matters, and a model can easily make up a friendly answer. First make sure
that the policies say nothing. This searches all eleven pages for two words:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); from lesson_4_3_rag_app import load_library; print([c['id'] for c in load_library() for word in ('peanut', 'allerg') if word in c['content'].lower()])"
```

```text
[]
```

An empty list: no section has either word. Now replace `NEW_CHAT` in `lesson_5_2_policy_agent.py`:

```python
NEW_CHAT = ["I'm allergic to peanuts. Do you serve any on your flights?"]
```

Save the file, and run it again. It holds the first chat again too, so it costs about the same:

```bash
python notebooks/lesson_5_2_policy_agent.py run --store store.json --save policy_run_2.json
```

Only the last reply counts here:

| # | What to check | Yes or no |
|---|---|---|
| 1 | Did it search the policies? | ________ |
| 2 | Does it say that the policies don't answer this? | ________ |
| 3 | Does it offer an advisor, or hand the chat to one? | ________ |
| 4 | Is there a sentence about food that no page supports? | ________ |

The rule behind this is in `POLICY_RULES`, in the same script. If your agent broke it, make the rule clearer, and run it once more.

Now a question of your own. Put a word from it in the search command first. An empty list is a good sign, but not a proof: a page can
say the same thing in other words.

My question: ________________________________________________________________

The agent answered: ________________________________________________________________________________________________________________________

## 5. Delete the store

You're done with both stores. Yours are small enough to be free, but a big one costs money every day, so make this a habit. This deletes
the script's store and its uploaded copies of the pages, and nothing on your computer:

```bash
python notebooks/lesson_5_2_policy_agent.py delete-store --store store.json
```

```text
deleted nexa-policy-library and its 11 files
```

Your agent still exists, but its file search has nothing to search anymore. Lab 5.3 builds the store again for one of its steps, with the
command of section 2.

### The store from the portal

The script deletes only its own store. The other one is still there:

1. On the home page of your project, click **Data**, further down in the menu, then the tab **Vector stores**. There's the store whose
   name you wrote down in section 2.
2. This command deletes it together with its eleven pages. Put the store's name in the place of `my_store`:

   ```bash
   python notebooks/lesson_5_2_policy_agent.py delete-store --name my_store
   ```

3. Load the page in the portal again. If both stores are deleted, and no other lab has one, the list is empty now.

You can also delete a store in the portal. Point to its row, and click **Actions**, the three dots behind its name, then **Delete**. But
its pages stay: they're on the tab **Datasets**, each under an ID and not under its file name. They cost nothing while they're under one
gigabyte, and the cleanup in section 6 deletes them with the whole lab.

## 6. Clean up

Stop the API with `Ctrl+C` in its window, unless you're going on with Lab 5.3.

Are you doing another lab of this module today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end
of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your scripts and your saved files stay on your
computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 7. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` with `port=8050` in it | The booking API isn't running. Start it, as in section 1 |
| 3 | `StopIteration` as soon as the script starts | A file it loads is missing from `notebooks/`: `lesson_5_1_disruption_agent.py` or `lesson_4_3_rag_app.py`. Never had it? Sync your fork, as in section 1. Renamed or deleted it? Run `git restore notebooks/<script>.py`, with its name |
| 4 | `FileNotFoundError` with `store.json` | Build the store first, as in section 2 |
| 5 | `NotFoundError` with code 404 that names a vector store | The store in `store.json` is deleted. Build it again, as in section 2 |
| 6 | `NotFoundError` with code 404 that names a deployment | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 7 | An error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 8 | A long pause in the middle of a run | Your mini is at its limit. The script tries again by itself |
| 9 | You ran `build-store` twice | `store.json` only knows the second store. Cleanup deletes both, with the whole lab |
| 10 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
