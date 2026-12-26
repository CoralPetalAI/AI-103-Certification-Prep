<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 4.2: Fields, Stream and Board

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 4.2

Turn twenty traveler messages into fields, stream one reply, and let a model read a departures board. Then give the nano the same
task and compare. All our runs together cost less than three cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Run the twenty messages at none and low](#2-run-the-twenty-messages-at-none-and-low) | 4.2.4, 4.2.6 |
| 3 | [Stream one reply](#3-stream-one-reply) | 4.2.5 |
| 4 | [Read the board at both detail levels](#4-read-the-board-at-both-detail-levels) | 4.2.7 |
| 5 | [Give the nano the same task](#5-give-the-nano-the-same-task) | 4.2.3, 4.2.8 |
| 6 | [Compare](#6-compare) | 4.2.8, 4.2.9 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran every call of this lab with this script between December 19 and 23, 2026, on a Mac, in a project of our own. The numbers
> below are from those runs. Yours will differ a little, and section 6 shows you how to compare. The steps in the portal weren't part of
> those runs. We've checked the command that deletes the nano, but not run it.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_4_2_model_calls.py`. If it isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then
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
`Resources/Lab 4.2 - Fields, Stream and Board.md` in your fork.

Now set up your lab in Azure. If it's still there from Lab 4.1, with the mini in it, go to the endpoint variable:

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

## 2. Run the twenty messages at none and low

The first run has reasoning off. The second lets the model think a little. Each takes about a minute:

```bash
python notebooks/lesson_4_2_model_calls.py structured --effort none --save structured_none.json
python notebooks/lesson_4_2_model_calls.py structured --effort low --save structured_low.json
```

Each run prints one line of counts. `topic_ok` and the other `_ok` fields count the answers that match the data. Fill in yours. You can
type into the fields of the PDF:

| # | Field | Ours, none | Ours, low | Yours, none | Yours, low |
|---|---|---|---|---|---|
| 1 | `topic_ok`, of 20 | 17 | 16 | ________ | ________ |
| 2 | `flight_ok`, of 20 | 20 | 20 | ________ | ________ |
| 3 | `booking_ok`, of 20 | 20 | 20 | ________ | ________ |
| 4 | `language_ok`, of 20 | 20 | 20 | ________ | ________ |
| 5 | `input_tokens` | 4,147 | 4,147 | ________ | ________ |
| 6 | `output_tokens` | 660 | 1,303 | ________ | ________ |
| 7 | `reasoning_tokens` | 0 | 600 | ________ | ________ |

Now look at the topics that don't match. This prints the message's ID, the model's topic and the topic in the data:

```bash
python -c "import json; [print(c['message_id'], '|', c['answer']['topic'], '|', c['truth']['topic']) for c in json.load(open('structured_none.json', encoding='utf-8'))['calls'] if not c['answer']['topic'] == c['truth']['topic']]"
```

To read a message, search `Datasets/messages.csv` for its `message_id`. Who's right, the model or the label? Every answer follows the
schema, and some are still wrong.

## 3. Stream one reply

```bash
python notebooks/lesson_4_2_model_calls.py stream --save stream.json
```

The script prints the reply, and then the times. Ours said:

```text
first text after 2.221 s, done after 2.703 s, 33 pieces
```

Open the script and find the loop in `stream()`. Which event carries the words, which one the usage, and what happens when an `error`
event comes in?

My first words came after ________ seconds, and the whole reply after ________ seconds.

## 4. Read the board at both detail levels

```bash
python notebooks/lesson_4_2_model_calls.py board --png board.png --save board.json
```

The script draws the board, `board.png`, and lets the model read it. Don't read its last lines yet, because they give the canceled
flights away. Open `board.png` first, and count the canceled flights yourself.

### By hand, in the playground

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Models**, in the menu, then
   `gpt-5.4-mini`.
2. Further down, under **Tools**, **Web search** is already on. Open the menu at the end of its row, and click **Remove**.
   Now the answer comes from your picture.
3. In the message box, click the paper clip, and attach your `board.png`.
4. Send this message:

   ```text
   A traveler sent this photo of a departures board. List the flight numbers shown as canceled.
   ```

5. Compare the answer with your own count. Is it right? The portal can't tell you: you'd have to compare every line by hand.

### With the script

Now look at what the script printed. It asked the same question at both detail levels, and gives you one line for each. Then come the
canceled flights in the data, so it knows the right answer.

| # | Detail | Tokens in, ours | Tokens in, yours | Did it find every canceled flight? |
|---|---|---|---|---|
| 1 | Low | 321 | ________ | ____________________ |
| 2 | High | 605 | ________ | ____________________ |

## 5. Give the nano the same task

Deploy the nano, with the same low quota as the mini:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-nano --model-name gpt-5.4-nano --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

When it says `Succeeded`, or a minute after `Creating`, run the same twenty messages on it, and let it read the board too:

```bash
python notebooks/lesson_4_2_model_calls.py structured --deployment gpt-5.4-nano --save structured_nano.json
python notebooks/lesson_4_2_model_calls.py board --deployment gpt-5.4-nano --save board_nano.json
```

Only the deployment's name has changed. The messages, the schema and the picture are the same.

## 6. Compare

Take the mini's numbers from sections 2 and 4, and the nano's from section 5. For the cost, multiply the tokens in by the first price
and the tokens out by the second, add the two, and divide by a million. The list prices are from December 18, 2026, for Data Zone
Standard in East US 2:

| # | What | Mini | Nano |
|---|---|---|---|
| 1 | Price of a million tokens in, and out | $0.825 and $4.95 | $0.22 and $1.375 |
| 2 | Topics right, of 20 | ________ | ________ |
| 3 | Flights, bookings and languages right, of 60 | ________ | ________ |
| 4 | Cost of the 20 messages (ours: $0.0067 and $0.0018) | ________ | ________ |
| 5 | Canceled flights found at low detail | ________ | ________ |
| 6 | Canceled flights found at high detail | ________ | ________ |

Your numbers won't be ours, so compare like this:

- **Tokens in** should match ours exactly: the same messages, the same schema and the same picture. If they don't, look at your data
  first, with `python validate_data.py`.
- **Topics** move by one or two between runs of the same model. Our nano got 19 right in one run and 17 in the next, with nothing
  changed. So a gap that small says nothing. Run both again, or test more messages.
- **Times** depend on your connection and on the hour. Compare your own two models with each other, never with ours.
- **The board at low detail** also changes from run to run. Run it a few times before you trust it.

I would use ____________________ to sort these messages, because ________________________________________.

Now delete the nano. First look at what's there. This only reads:

```bash
az cognitiveservices account deployment list -g rg-ai103-lab -n <name> --query "[].id" --output tsv
```

Each line is the long ID of one deployment. Take the one that ends with `/deployments/gpt-5.4-nano`, and delete only that. The command doesn't
ask first, and it prints nothing when it works:

```bash
az resource delete --ids "<the long ID>"
```

## 7. Clean up

Are you doing Lab 4.3 today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end of the last lab you
do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your saved files stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `No CSV files in`, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, or a sign-in error | See rows 1 to 4 of section 8 in Lab 4.1 |
| 2 | `NotFoundError` with code 404 | The script can't find the deployment. Check that it's called `gpt-5.4-mini` or `gpt-5.4-nano`. If it's new, wait five minutes |
| 3 | `AuthenticationError` with code 401, or `PermissionDeniedError` with code 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 4 | `RateLimitError` with code 429 | Your quota for this minute is used up. Wait a minute, then run the same command again. It starts from the first message. If the error comes back, your mini may have only 10 units: the deploy command of section 1 sets it to 50 |
| 5 | A deployment fails with `InsufficientQuota`, or with a message about the model's version | See rows 1 to 3 of section 7 in Lab 2.2. With a smaller capacity you'll see row 4 of this table more often |
| 6 | `APIConnectionError` or `APITimeoutError` | One call got lost on the way. Run the same command again |
| 7 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
