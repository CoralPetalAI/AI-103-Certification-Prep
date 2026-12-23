<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 2.2: Two Models on One Task Set

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 2.2

Deploy the mini and the nano, run the lesson's forty messages on both, and choose one from your own numbers. Our two
runs together cost less than one cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Deploy the two models](#2-deploy-the-two-models) | 2.2.9 |
| 3 | [Run the task set on both](#3-run-the-task-set-on-both) | 2.2.6 |
| 4 | [Compare](#4-compare) | 2.2.6 |
| 5 | [Choose](#5-choose) | 2.2.6 |
| 6 | [Clean up](#6-clean-up) | 1.4.8 |
| 7 | [If something goes wrong](#7-if-something-goes-wrong) | Any time |

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_2_2_model_compare.py`. If it isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then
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

Then set up your lab in Azure. If it's still there from Lab 2.1, skip this step:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name`, which you need below. It also gives you the **Foundry User** role, and that can take up to five
minutes to work.

## 2. Deploy the two models

Setup doesn't deploy a model, so you do that here. Put your own name in both commands, and run them one after the other.
Every command in this lab is one line. If you're reading the PDF, copy the commands in sections 2, 3 and 7 from
`Resources/Lab 2.2 - Two Models on One Task Set.md` in your fork.

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-nano --model-name gpt-5.4-nano --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in each answer. If one says `Creating`, ask again after a minute, for the nano with its own name:
`az cognitiveservices account deployment show -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --query properties.provisioningState --output tsv`.

| # | Option | What it means here |
|---|---|---|
| 1 | `--deployment-name` | The name your code calls. It's the model's own name, because the script looks up the price by it |
| 2 | `--sku-name DataZoneStandard` | The deployment type we used in the lesson. You pay for the tokens you use, and nothing while it's idle |
| 3 | `--sku-capacity 50` | The low quota. For both models, 50 means 50 requests and 50,000 tokens a minute: enough for forty short calls, and still a stop for a runaway loop |

## 3. Run the task set on both

```bash
python notebooks/lesson_2_2_model_compare.py --name <name> --deployments gpt-5.4-mini gpt-5.4-nano
```

Each model takes about a minute and a half, and prints one line when its forty messages are done. This is what our two
lines said on December 23, 2026:

| # | Model | Flight | Language | Tokens in | Tokens out | Median | Cost |
|---|---|---|---|---|---|---|---|
| 1 | gpt-5.4-mini | 37/40 | 40/40 | 3,944 | 645 | 1.987 s | $0.0064 |
| 2 | gpt-5.4-nano | 39/40 | 40/40 | 3,944 | 640 | 2.094 s | $0.0017 |

Yours will be a little different. The models can answer differently each time, and your connection isn't ours.

## 4. Compare

Fill this in from your own two lines. You can type into the fields of the PDF:

| # | What | gpt-5.4-mini | gpt-5.4-nano |
|---|---|---|---|
| 1 | Flight numbers right, of 40 | ________ | ________ |
| 2 | Languages right, of 40 | ________ | ________ |
| 3 | Median seconds a call | ________ | ________ |
| 4 | Cost of 40 messages | ________ | ________ |
| 5 | Cost of 100,000 messages: row 4 times 2,500 | ________ | ________ |

Then look at the misses. The script saves every answer in the root of your fork, in `model_compare_gpt-5.4-mini.json` and
`model_compare_gpt-5.4-nano.json`. Search each file for `"flight_ok": false`, and compare the `answer` with the `truth`.
To read the message itself, search `Datasets/messages.csv` for its `message_id`.

If you have another three minutes, run the set again and see what moves. The second run replaces both files, so fill in
the table first.

## 5. Choose

Before you decide, ask yourself two things. Is the gap between the two models bigger than what a second run would
change? And what does a wrong flight number cost Nexa Air? Then write your line:

I choose __________________ for this task.

My reason, in one line: ____________________________________________________________

> [!IMPORTANT]
> Keep `model_compare_gpt-5.4-mini.json` in the root of your fork. Lesson 3.2 reads it.

## 6. Clean up

Cleanup deletes the whole group `rg-ai103-lab` without asking, with both deployments in it. Your saved files stay on your
computer.

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 7. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | A deployment fails with `InsufficientQuota` | Use a smaller `--sku-capacity`, for example 10. The script then waits when the service asks it to, so the run takes a few minutes longer. If you have no quota at all for a model, use `--sku-name GlobalStandard` for it, which has its own quota. The script's price is for Data Zone Standard, so your cost is then an estimate |
| 2 | `InsufficientQuota` with Global Standard too | A free trial may have no quota for these models. Ask for more with Microsoft's quota request form: [aka.ms/oai/stuquotarequest](https://aka.ms/oai/stuquotarequest) |
| 3 | A deployment fails, and the message mentions the model's version | Microsoft may have replaced it. The command under this table prints the current version: use that one |
| 4 | `az cognitiveservices account show failed` | Copy the name again from the end of setup, and check that you're signed in: `az login` |
| 5 | `HTTP 401` or `HTTP 403` | Your role isn't active yet. Wait at least five minutes after setup has given it to you, then run the script again |
| 6 | `HTTP 404` | The script can't find the deployment. Check both deployment names. If the deployment is new, wait five minutes |
| 7 | `HTTP 429` | Your quota was still used up after the script's own waits. Give it a minute, then run the script again for that one model |
| 8 | `HTTP 500` or `HTTP 503`, or a long error that ends in `URLError`, `RemoteDisconnected` or `TimeoutError` | One call got lost on the way. Run the script again. For one model only, name just that one after `--deployments` |
| 9 | `no list price` | The deployment has another name than its model. The answers still count, only the price is missing |
| 10 | `No module named` and a name, or `command not found: python` | Your environment is off, or you're not in the root of your fork. See section 1 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

For row 3, this command prints the nano's current version. It only reads. For the mini, change the name in it:

```bash
az cognitiveservices model list --location eastus2 --query "[?model.name=='gpt-5.4-nano'].model.version" --output tsv
```

The same version can come up twice. If you see two different ones, use the later date.

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
