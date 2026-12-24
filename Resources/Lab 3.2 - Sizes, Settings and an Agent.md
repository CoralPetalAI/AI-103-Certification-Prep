<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 3.2: Sizes, Settings and an Agent

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 3.2

Size Nexa Air's deployments, read the settings of a deployment of your own, write the settings for the US and the EU, and
run the triage agent. You pay only for the agent's one call: ours cost about a hundredth of a cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 2.2 |
| 2 | [Run the sizing](#2-run-the-sizing) | 3.2.4, 3.2.5 |
| 3 | [Deploy the mini](#3-deploy-the-mini) | 3.2.7 |
| 4 | [Read your deployment's settings](#4-read-your-deployments-settings) | 3.2.7 |
| 5 | [Write the settings for the US and the EU](#5-write-the-settings-for-the-us-and-the-eu) | 3.2.6, 3.2.7 |
| 6 | [Run the triage agent](#6-run-the-triage-agent) | 3.2.8 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The file `model_compare_gpt-5.4-mini.json` in the root of your fork. Your run in Lab 2.2 saved it.
- The scripts `notebooks/lesson_3_2_deployment_sizing.py` and `notebooks/lesson_3_2_triage_agent.py`. If they aren't in your fork yet, open
  your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Every command in this lab is one line. If you're reading the PDF, copy the longer ones in sections 3, 4 and 6 from
`Resources/Lab 3.2 - Sizes, Settings and an Agent.md` in your fork.

## 2. Run the sizing

This part runs on your computer, without Azure:

```bash
python notebooks/lesson_3_2_deployment_sizing.py
```

The table has one row for each kind of hour, for all contacts and for each data zone. `year_peak` is the busiest hour of the
year, and the last column is the capacity it needs. With one call per conversation, yours should be the lesson's: 47 units for
the US and 3 for the EU. Now try three calls per conversation:

```bash
python notebooks/lesson_3_2_deployment_sizing.py --calls 3
```

Fill in the last column. You can type into the fields of the PDF:

| # | Busiest hour of the year | Units with 1 call | Units with 3 calls |
|---|---|---|---|
| 1 | US | 47 | ________ |
| 2 | EU | 3 | ________ |

Which of the two limits decides: requests a minute, or tokens a minute? Compare the RPM and TPM columns with what one unit
buys. The line above the table tells you that.

## 3. Deploy the mini

Set up your lab in Azure. If it's still there from another lab, skip this step. Setup can take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. You need both below. If you skipped setup,
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints the name, and your endpoint is
`https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`. Setup also gives you the **Foundry User** role, and that can take up
to ten minutes to work.

Then deploy the mini, with the ten units from the lesson. The deployment costs nothing while it's idle:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 10
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --query properties.provisioningState --output tsv`.

## 4. Read your deployment's settings

This only reads, and it's free:

```bash
python notebooks/lesson_3_2_deployment_sizing.py --show --name <name>
```

Find these six settings in the JSON at the top:

| # | Setting | Where it stands |
|---|---|---|
| 1 | The name your code calls | `name`, the first line |
| 2 | The deployment type | `sku`, then `name` |
| 3 | The capacity, in units | `sku`, then `capacity` |
| 4 | The model and its version | `model` |
| 5 | How it moves to a new model version | `versionUpgradeOption` |
| 6 | The guardrail | `raiPolicyName` |

Your command in section 3 named no upgrade option and no guardrail, so Azure filled in the last two. Ours say
`OnceNewDefaultVersionAvailable`, so the deployment moves when a new default version arrives, and `Microsoft.DefaultV2`.

The last line says what your capacity buys. Ours was `This deployment: 10 units = 10 RPM, 10,000 TPM`. Which rows of the
table above it would this deployment carry, and which not?

## 5. Write the settings for the US and the EU

Now write the settings for Nexa Air's two production deployments. Nothing gets deployed here. Take the sizes from section 2,
with one call per conversation, and your quota from Lab 3.1:

| # | Setting | US deployment | EU deployment |
|---|---|---|---|
| 1 | Region of the Foundry resource | ____________________________ | ____________________________ |
| 2 | Deployment name | ____________________________ | ____________________________ |
| 3 | Model and version | ____________________________ | ____________________________ |
| 4 | Deployment type | ____________________________ | ____________________________ |
| 5 | Capacity, in units | ____________________________ | ____________________________ |
| 6 | Version upgrade option | ____________________________ | ____________________________ |
| 7 | Guardrail | ____________________________ | ____________________________ |

Then check your own table. Does each size cover the busiest hour of its own zone, and does it fit your quota? Does each request stay in
its zone? What happens on the day your model version retires?

Keep the table. Lesson 3.3 puts these settings into code, and the first project asks for them again.

## 6. Run the triage agent

The script creates the agent on your deployment, asks it one question in Spanish, prints the answer, and deletes the agent.
This is the one step that costs money, about a hundredth of a cent. Put your `projectEndpoint` from setup in the command:

```bash
python notebooks/lesson_3_2_triage_agent.py --endpoint <projectEndpoint>
```

This is our run, from December 23, 2026:

```text
Agent nexa-triage, version 1, on deployment gpt-5.4-mini
{"flight_number":"214","language":"es"}
tokens: 77 in, 14 out
Deleted the agent (cleanup).
```

Want to try your own message? Change `MESSAGE` in the script, and run it again. It costs about the same.

## 7. Clean up

The script deleted its agent, but your deployment is still there. Cleanup deletes the whole group `rg-ai103-lab` without
asking, with the deployment in it. Your files stay on your computer.

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`. Lab 3.3 needs the same setup, so if you do it in
the same sitting, clean up once, at the end of Lab 3.3.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named` and a name, `command not found: python`, or `can't open file` | Your environment is off, or you're not in the root of your fork. See section 1 |
| 2 | `No CSV files in` and a path | Run `python generate_data.py` in the root of your fork (Lesson 1.5) |
| 3 | `model_compare_gpt-5.4-mini.json isn't here` | Do sections 1 to 3 of Lab 2.2 for the mini. Its forty messages cost less than one cent |
| 4 | `Please run 'az login'`, or `ClientAuthenticationError` | Sign in with `az login`, then run the command again |
| 5 | The deployment fails with `InsufficientQuota`, or with a message about the model's version | See rows 1 to 3 of section 7 in Lab 2.2 |
| 6 | `ResourceNotFound`, or `(NotFound)` | Copy the name again from the end of setup. If you've cleaned up since, or skipped the mini, do section 3 |
| 7 | The agent script ends in `Failed to resolve` | The endpoint is misspelled. Copy `projectEndpoint` again from the end of setup |
| 8 | The agent script stops with an error that mentions permission, access or the deployment | Check that section 3 ended with `Succeeded`. Then wait up to ten minutes, because a new role or deployment needs time, and run it again |
| 9 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
