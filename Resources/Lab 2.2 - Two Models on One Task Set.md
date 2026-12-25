<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 2.2: Two Models on One Task Set

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 2.2

Deploy the mini and the nano, in the Foundry portal or with a command, try one message by hand, run the lesson's forty
messages on both, and choose one from your own numbers. Our two runs together cost less than one cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Deploy the two models](#2-deploy-the-two-models) | 2.2.5a, 2.2.5b |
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

Setup prints a `name`, which you need below. It also gives you the **Foundry User** role, and that can take up to ten
minutes to work.

## 2. Deploy the two models

Setup doesn't deploy a model, so you do that here. There are two ways, and both give you the same deployments: click through
the Foundry portal, as in the lesson, or run a command. Do it once in the portal, so you know the form. After a cleanup,
the command is quicker.

### In the Foundry portal

1. Open [ai.azure.com](https://ai.azure.com) and sign in with the account of your Azure subscription. If you see a switch
   called **New Foundry** at the top, turn it on.
2. At the top left, open the project `nexa-air-lab`. Now you're on its home page.
3. In the menu, click **Catalog**, then the tab **Models**.
4. Search for `gpt-5.4-mini`, and open its page.
5. Click **Deploy**, then **Custom settings**.
6. Fill in the form with your four decisions:

   | # | Field | What to enter |
   |---|---|---|
   | 1 | The model | It's in the form's title: **Deploy gpt-5.4-mini** |
   | 2 | **Deployment name** | `gpt-5.4-mini`, the model's own name. The script looks up the price by it |
   | 3 | **Deployment type** | **Data Zone Standard** |
   | 4 | **Tokens per Minute Rate Limit** | `50000` |

7. Click **Deploy**, and wait a moment.
8. Do the same for the nano: steps 3 to 7, with `gpt-5.4-nano` as the model and as the name.
9. In the menu, click **Models**. Both deployments are in the list, and both say **Succeeded**.

### Or with a command

Put your own name in both commands, and run them one after the other. Every command in this lab is one line. If you're
reading the PDF, copy the commands in sections 2, 3 and 7 from `Resources/Lab 2.2 - Two Models on One Task Set.md` in your
fork.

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

### Try one message in the playground

Before the big test, look at one answer yourself.

1. In the portal, click **Models** in the menu, then `gpt-5.4-mini`. Its playground opens.
2. Clear the box **Instructions**, and paste in the script's own instructions:

   ```text
   You read messages that travelers sent to Nexa Air. Reply with JSON only: {"flight_number": the digits of the Nexa Air flight number in the message, or null if there is none, "language": the ISO 639-1 code of the language the message is written in}.
   ```

3. Further down, under **Tools**, **Web search** is already on. Open the menu at the end of its row, and click **Remove**.
   Web search can cost extra, and it can send data outside the area that Azure's compliance rules cover. A traveler's
   message is personal, so it stays inside.
4. Send this message, the one from the lesson:

   ```text
   Mein Flug Nexa Air 485 am 30/12 hatte etwa fünf Stunden Verspätung. Steht mir eine Entschädigung zu? HMP9QN Meine E-Mail-Adresse ist traveler0@example.com.
   ```

5. Is the flight number right? And the language?
6. Now the nano. Click **Models** again. The portal asks whether to leave without saving: click **Leave without saving**,
   then `gpt-5.4-nano`. Its page starts fresh, so repeat steps 2 to 4 there: the same instructions, web search removed,
   the same message. Do both models give you the same answer? One model may write
   `"485"` and the other `485`, without quotes. That's the same flight number, and the script in section 3
   counts both as right.

The page also has a **Compare models** button, which sends one message to two models at once. On December 25, 2026, the
second model didn't get the instructions in that view, so it answered like a chatbot. For a fair test, use each model's
own page.

One message can't tell you which model is better. That's what the forty are for.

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
| 5 | `HTTP 401` or `HTTP 403` | Your role isn't active yet. Wait up to ten minutes after setup has given it to you, then run the script again |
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
