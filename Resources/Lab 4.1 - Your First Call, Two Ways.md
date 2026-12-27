<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 4.1: Your First Call, Two Ways

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 4.1

Connect to your Foundry project without a key. Make your first call by hand, then the same call with two clients, and then make two
calls fail on purpose. You pay only for the calls that work: ours cost less than a tenth of a cent together.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Set up, and deploy the mini](#2-set-up-and-deploy-the-mini) | 1.4, 4.1.3 |
| 3 | [Set the endpoint variable](#3-set-the-endpoint-variable) | 4.1.3, 4.1.3a |
| 4 | [Make the first call both ways](#4-make-the-first-call-both-ways) | 4.1.4a, 4.1.5, 4.1.6 |
| 5 | [Make two calls fail](#5-make-two-calls-fail) | 4.1.7 |
| 6 | [Write down the usage fields](#6-write-down-the-usage-fields) | 4.1.5 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the script's calls of sections 4 and 5 on December 19, 2026, on a Mac, in a project of our own. The outputs below are ours.
> The steps in the portal weren't part of that run. Setup, deployment and cleanup are the commands of your earlier labs.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_4_1_first_call.py`. If it isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then
  **Update branch**, and run `git pull`.
- **Only if you set up the pipeline of Lab 3.3:** this update changes its workflow file, so **Sync fork** may start it. If your lab is
  cleaned up, or you don't want a run, first delete the variable `AZURE_CLIENT_ID` in your fork. Section 5.3 of Lab 3.3 shows where it is,
  and how to get it back.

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
`Resources/Lab 4.1 - Your First Call, Two Ways.md` in your fork.

## 2. Set up, and deploy the mini

Set up your lab in Azure. If it's still there from another lab, skip this step. Setup can take 15 minutes or more when Azure is
slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. You need both. It also gives you the **Foundry User** role, and that can take up to ten
minutes to work. If you skipped setup, `az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your
`<name>`, and your endpoint is `https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`.

Then deploy the mini. It costs nothing while it's idle:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --query properties.provisioningState --output tsv`.

The 50 in the deploy command means 50 requests and 50,000 tokens a minute, and all the labs of this module use it. If you still
have a mini with 10 units from Lab 3.2, the same command raises it to 50. Ours took five seconds. Look for `"capacity": 50` in the
answer.

## 3. Set the endpoint variable

The script reads your project's address from an environment variable, so there's no address in the code. Setup printed that address.
You also find it in the portal, with the other thing your code needs, the deployment's name:

1. Open [ai.azure.com](https://ai.azure.com) and sign in with the account of your Azure subscription. At the top left, open the
   project `nexa-air-lab`. You're on its home page.
2. Find **Project endpoint**. It has a button to copy it.
3. There's also an **Azure OpenAI endpoint**. It only reaches the models, and you don't need it here.
4. Read what the page says about keys. They're switched off for this project.
5. In the menu, click **Models**. The first column is your deployment's name. That's the one your code needs. Beside it is the
   model's name in the catalog.

Now set the variable. Put in your `projectEndpoint`:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
```

The variable lives in this one terminal window. When you open a new one, set it again.

## 4. Make the first call both ways

### First by hand, in the playground

1. On the home page of your project in the Foundry portal, click **Models**, in the menu, then `gpt-5.4-mini`. Its playground
   opens.
2. Clear the box **Instructions**, and paste in the script's own instructions:

   ```text
   You help Nexa Air advisors. In one sentence, say what this traveler needs.
   ```

3. Further down, under **Tools**, **Web search** is already on. Open the menu at the end of its row, and click **Remove**.
   A traveler's message is personal, and web search can send data outside the area that Azure's compliance rules cover.
4. Send this message, from the storm's second day:

   ```text
   I've been trying to change my flight for an hour. The app keeps failing. Booking P6RK8V, I need anything to Paris today.
   ```

5. Read the answer. Would an advisor know what to do?
6. An app can't click, so click **Continue in code**. The portal writes a sample call for you, with a question of its own.
   Find three things in it: the endpoint, how it signs in, and the deployment's name.

### Then in code

The script makes the same call twice, first with the Foundry SDK, then with the OpenAI library on its own:

```bash
python notebooks/lesson_4_1_first_call.py --client sdk
python notebooks/lesson_4_1_first_call.py --client openai
```

Each run prints the traveler's message, the model's answer, and one line about the call. This is the last line of our two runs:

```text
Model: gpt-5.4-mini · status: completed · tokens: 57 in, 30 out · 2.32 s
Model: gpt-5.4-mini · status: completed · tokens: 57 in, 25 out · 2.41 s
```

Your tokens in should be 57 too, because the message and the instructions are the same. The words, the tokens out and the time will
differ, because the model can answer differently each time.

Now open the script in VS Code and compare `with_sdk()` with `with_openai()`. Where does the endpoint go in each? What stands where a
key would go?

## 5. Make two calls fail

```bash
python notebooks/lesson_4_1_first_call.py --errors
```

These calls stop before any model runs, so they're free. This is what ours printed under the message:

```text
wrong deployment name: 404 NotFoundError
token for the wrong audience: 401 AuthenticationError
```

Read both codes in your own output, then look at `errors()` in the script. What's wrong with each call? You can type into the fields of
the PDF:

| # | Call | Code | What I would check first |
|---|---|---|---|
| 1 | Wrong deployment name | ________ | ______________________________ |
| 2 | Token for the wrong audience | ________ | ______________________________ |

A missing role often gives the same code as the second call. That's why you read the whole message when a call of your own fails. This
script prints only the code and the error's name.

## 6. Write down the usage fields

Take the numbers from your two runs in section 4:

| # | What | Foundry SDK | OpenAI library |
|---|---|---|---|
| 1 | Tokens in | ________ | ________ |
| 2 | Tokens out | ________ | ________ |
| 3 | Seconds | ________ | ________ |

What did one call cost? The mini's list price was $0.825 for a million tokens in and $4.95 for a million tokens out, for Data Zone
Standard in East US 2 on December 18, 2026. Multiply your tokens in by the first price and your tokens out by the second, add the
two, and divide by a million. Our first call comes to about $0.0002.

One call costs me $ ____________, and 100,000 calls cost $ ____________.

## 7. Clean up

Are you doing Lab 4.2 today? Then keep the lab: it needs the same setup and the same mini, and an idle deployment costs nothing. Clean
up at the end of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, with the deployment in it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named` and a name, `can't open file`, or `command not found: python` | Your environment is off, or you're not in the root of your fork. See section 1 |
| 2 | `No CSV files in` and a path | Run `python generate_data.py` in the root of your fork (Lesson 1.5) |
| 3 | `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | The variable isn't set in this terminal window. See section 3 |
| 4 | `DefaultAzureCredential failed`, with `Please run 'az login'` in the list | Sign in with `az login`, then run the script again |
| 5 | `APIConnectionError: Connection error` | The address is wrong. Copy `projectEndpoint` again from the end of setup. If you've cleaned up since, run setup again |
| 6 | `NotFoundError` with code 404 from `--client` | Check that the deployment is called `gpt-5.4-mini`, and that the endpoint ends with `/api/projects/nexa-air-lab`. If the deployment is new, wait five minutes |
| 7 | `AuthenticationError` with code 401, or `PermissionDeniedError` with code 403, from `--client` | Your role isn't active yet. Wait up to ten minutes after setup has given it to you, then run the script again |
| 8 | `None` instead of a code, or 401 twice, from `--errors` | Something else stopped the calls: your sign-in, the address or your role. Run `--client sdk`, and look up its error in rows 4 to 7 |
| 9 | The deployment fails with `InsufficientQuota`, or with a message about the model's version | See rows 1 to 3 of section 7 in Lab 2.2 |
| 10 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
