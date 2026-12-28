<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Project 1: Nexa Air's Foundry Platform Blueprint

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Project 1, Lessons P1.1 and P1.2

This is the brief for your first project: what the Chief Technology Officer asks for, what you hand in, and the five steps that get
you there. Lesson P1.2 explains the approach. There are no results in here, because those are yours to find.

| # | Section | Lesson |
|---|---|---|
| 1 | [The request](#1-the-request) | P1.1.1 |
| 2 | [What you hand in](#2-what-you-hand-in) | P1.1.3, P1.1.4, P1.2.7 |
| 3 | [Before you start](#3-before-you-start) | 1.4, 3.3 |
| 4 | [Step 1: Services and layout](#4-step-1-services-and-layout) | P1.2.2 |
| 5 | [Step 2: Measure the agent's call](#5-step-2-measure-the-agents-call) | P1.2.3 |
| 6 | [Step 3: Demand and the bill](#6-step-3-demand-and-the-bill) | P1.2.4 |
| 7 | [Step 4: Sizes and quota](#7-step-4-sizes-and-quota) | P1.2.5 |
| 8 | [Step 5: The platform as code](#8-step-5-the-platform-as-code) | P1.2.6 |
| 9 | [Your one page](#9-your-one-page) | P1.2.7, P1.2.8 |
| 10 | [Push and check the box](#10-push-and-check-the-box) | P1.2.8 |
| 11 | [Clean up](#11-clean-up) | P1.2.8 |
| 12 | [If something goes wrong](#12-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran steps 1 to 4 on a Mac, the starter's call on a real model included. On December 23, 2026, we deployed our Bicep file at lab sizes
> with the Azure CLI, without the image model. On December 24, Azure's fraud protection stopped `azd provision` at the mini (section 12, row 8).
> On December 26, `azd provision` ran to its end, the mini included. We haven't run the pipeline, section 8.4, in this project. What we say about
> it comes from Lab 3.3, where the same command, `azd pipeline config`, and the pipeline ran to their end. The look into the Foundry portal, in
> section 8.3, wasn't part of those runs. We haven't tried Windows or Linux. So your screen may differ from the words here. If a step stops, look
> in section 12 first, then ask the Petal Agent or your instructor.

## 1. The request

> Before we build a single agent: which models, what layout, what will it cost us a month, and can we stand the whole thing up again
> from code? I need a blueprint by Friday, February 19: the services for the twelve requests, the deployments and their sizes from
> our 2026 contact profile, the monthly cost at full US rollout against my $30,000 cap, and the platform stood up as code with a
> pipeline.
>
> *Chief Technology Officer, February 1, 2027*

The memo is in your data: `Datasets/documents/engagement/memo-p1.md`. The cap is requirement 8 in `architecture-requirements.md`, in
the same folder. Your layout has to answer all eight requirements.

## 2. What you hand in

Four things, all in your fork:

| # | File | What it is |
|---|---|---|
| 1 | `projects/p1/blueprint.py` | The script that works out every number. The starter is already there |
| 2 | `projects/p1/infra/` | The Bicep file, its parameters, and the sizes it reads |
| 3 | `projects/p1/azure.yaml` and `.github/workflows/p1-platform.yml` | The azd project and the pipeline |
| 4 | `projects/p1/blueprint.md` | One page for the Chief Technology Officer |

Your page answers five questions, and each one has its step:

| # | Question | Step |
|---|---|---|
| 1 | Which service and model for each request? | 1 |
| 2 | What layout? | 1 |
| 3 | Which deployments, and how big? | 4 |
| 4 | What will the disruption agent cost a month, at full US rollout? | 2 and 3 |
| 5 | Can we stand it all up again from code? | 5 |

Set these rules before you see a result:

- Every number is measured, or labeled as an assumption.
- The script prints every number your page uses.
- Budget for the busiest month, not the average.
- Draw bars from zero.
- Put the answer first.

## 3. Before you start

- Your fork, with the scripts of Labs 2.1, 2.2, 3.1, 3.2 and 3.3, and the Nexa Air data in `Datasets/` (Lesson 1.5). If the folder
  `projects/p1` isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- What you wrote down in Module 3: your layout, your sizes and your quota.
- **Cost:** the probe in step 2 calls a real model and costs a few cents at most. Nothing else here calls one. The deployments cost
  nothing while they're idle, and GitHub runs the pipeline for free in a public fork.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Steps 1, 3 and 4 run on your computer. Step 2 needs your lab in Azure, and so does step 5. If it's still there from Lab 3.3, skip
this. Setup can take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Every command in this brief is one line. If you're reading the PDF, copy the commands from
`Resources/Project 1 - Nexa Air Foundry Platform Blueprint.md` in your fork.

Now open `projects/p1/blueprint.py` in VS Code. The plumbing is written: it loads your earlier scripts, opens the data and makes one
call to a model. The parts marked `TODO` are yours. A step that isn't written yet says so and stops.

## 4. Step 1: Services and layout

```bash
python projects/p1/blueprint.py services
```

It prints your service map from Lab 2.1, one line for each of the twelve requests. Then it stops, because the rest is yours:

1. Read the map again. If you'd choose differently today, change it, and be ready to say why.
2. Let the script count the requests per service.
3. List the models that the platform has to deploy. A model that two requests share is one deployment.
4. Take your diagram from Lab 3.1, and check it against the eight requirements, one by one. Which ones can't your lab show, and what
   would production do?

**Check yourself:** do your counts add up to twelve? Can you point to the place in your layout that answers each requirement?

## 5. Step 2: Measure the agent's call

The disruption agent doesn't exist yet. But you know what its first call will carry, so you can build that call and measure it:

| # | Part | Where it comes from |
|---|---|---|
| 1 | The instructions | `Datasets/documents/engagement/agent-brief-disruption.md` |
| 2 | Six tool definitions | The same brief names the tools. `tool()` in the starter writes one in the right form |
| 3 | A policy passage | A page in `Datasets/documents/policy/`. Take the part that answers a traveler with a canceled flight |
| 4 | The traveler's message | The tables `messages` and `contacts`: US contact centers, web chat and app messaging |

Set `DEPLOYMENT` at the top of the script to the model from step 1. Then write `agent_instructions()`, `TOOLS` and `probe()`. Keep the
sample small. Sort the messages before you take the first ones, so that the same run gets the same sample. Save the token counts and
the names of the tools the model asked for, but not the travelers' words: this file goes into your fork.

The probe needs a deployment to call. If your lab has none, make one with 10 units, under the name you gave `DEPLOYMENT`. For the
mini, that's:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 10
```

Your `<name>` is the one setup printed. `az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints it
again. Then run the probe, once:

```bash
python projects/p1/blueprint.py probe --endpoint https://<name>.openai.azure.com/
```

With 10 units, Azure lets through ten requests or 10,000 tokens a minute, whichever runs out first. Each call counts for its prompt
plus the 800 output tokens it may use, so expect fewer than ten calls a minute. The starter waits and tries again by itself.

**Check yourself:** is the call bigger than your triage call from Lab 2.2? If not, a part is missing. Did the model answer, or did it
ask for a tool first? What does that say about the number of calls in a conversation?

## 6. Step 3: Demand and the bill

Write `demand()` first. It runs on your data and costs nothing:

1. Count the 2026 conversations of US web chat and app messaging, month by month, from `contact_volume_hourly`. Use `offered`, not
   `handled`: the agent will also meet the travelers who gave up waiting. Find the average month and the busiest one.
2. Find the disruption days, from `flights`: the days when more than 8% of departures were canceled at either hub. What share of the
   year's chat and app contacts lands on them? Count all three centers for this one, and days in UTC.

```bash
python projects/p1/blueprint.py demand
```

Then write `cost()`. The monthly bill is *conversations × calls in each one × cost of a call + search service*:

- **The cost of a call** comes from your probe's tokens and the price sheet of Lab 2.2. Input and output have different prices.
- **The calls** are an assumption: start with 3, as in Lab 3.2, and label it.
- **The conversations**: price every one that reaches US chat or the app. That's the ceiling.
- **The search service**: look up the hourly price of the Basic tier in your region on Azure's page
  [Azure AI Search pricing](https://azure.microsoft.com/pricing/details/search/). It bills by the hour, used or not.

```bash
python projects/p1/blueprint.py cost
```

Then turn it around: how many calls, or tokens, would the cap allow per conversation in the busiest month?

**Check yourself:** do you have twelve months, and does your page name the busiest one? Is the price per million tokens, and did you
divide by a million? Does the bill change when you run `cost --calls 6`?

## 7. Step 4: Sizes and quota

Your functions from Lab 3.2 do most of the work: `load("sizing")` in the starter opens that script. This time, use the agent's tokens
per call from your probe, and three calls per conversation.

1. For each zone, take the busiest hour of the year.
2. Work out the units by requests, and the units by tokens. The larger number counts. Round up.
3. Hold the US number against your quota from Lab 3.1. If it doesn't fit, your page has to say so.

```bash
python projects/p1/blueprint.py sizes
```

**Check yourself:** is the busiest hour in the busiest month? Which of the two limits decides, and would that change once the later
calls of a conversation carry more tokens?

## 8. Step 5: The platform as code

### 8.1 Write the sizes and copy your files

Write `code()`. It saves your sizes to `projects/p1/infra/deployments.json`, one list per zone, so that the Bicep file can read them
and nobody types a capacity by hand. Both lists need the agent's model, with its size from step 4. You can add a model from an earlier
lab, with that lab's type and units. The others can wait for their lessons.

Start from your files of Lab 3.3. Copy them only once, because a second copy would undo your changes:

```bash
cp -r infra projects/p1/infra
cp azure.yaml projects/p1/azure.yaml
cp .github/workflows/foundry-cicd.yml .github/workflows/p1-platform.yml
python projects/p1/blueprint.py code
```

Then change the copies. Leave the originals as they are:

| # | File | What to change |
|---|---|---|
| 1 | `infra/main.bicep` | Read `deployments.json` with `loadJsonContent()` instead of the list in the file. Add a parameter `zone` that picks the list, and a parameter `capacityCap` that no deployment may go over. Make one project per agent, not one project. Make the deployments wait for all of them |
| 2 | `infra/main.parameters.json` | Fill in the two new parameters from the azd environment: `${NEXA_ZONE}` and `${NEXA_CAPACITY_CAP}` |
| 3 | `azure.yaml` | A name of its own, `nexa-air-platform`, and a comment that lists the environments you'd use: one per zone and stage |
| 4 | `p1-platform.yml` | Keep the job `platform` and delete the other two. Change `name:`, the `paths:` line and the concurrency group. Let the job work in `./projects/p1`. The job `agent` shows how, with its `working-directory`. Set your two new values where the job creates its azd environment |

Two operations at once on the same Foundry resource fail with `RequestConflict`. So create the projects one at a time, with
`@batchSize(1)`, as Lesson 3.3's file does for the deployments.

### 8.2 Compile and preview

```bash
cd projects/p1
az bicep build --file infra/main.bicep
```

No output means no mistakes. Does your zone's list have the image model in it? Then check its quota first, as in Lab 3.3, section 3.
Without two free units, take it out of `deployments.json` for your lab. Now preview. This changes nothing, and it's free:

```bash
az deployment group what-if -g rg-ai103-lab --template-file infra/main.bicep --parameters zone=us foundryName=<name> capacityCap=10
```

You should find a `+` line for each project. The lab's own project gets a `*`: it stays as it is. Your Foundry resource shows up as `~`
Modify. Most of that is noise, and the changed tags are real, as in Lab 3.3. If your mini is there already, it's a `~` line too. No
deployment should have more than 10 units.

### 8.3 Provision at lab sizes

You're still in `projects/p1`. (Your script runs only from the root of your fork. From here, it stops with `can't open file`.) Create one
azd environment, for the US zone and your lab. The first command prints the ID that the second one needs:

```bash
az account show --query id --output tsv
azd env new dev-us --subscription <subscription-id> --location eastus2
azd env set AZURE_RESOURCE_GROUP=rg-ai103-lab
azd env set AZURE_FOUNDRY_NAME=<name>
azd env set AZURE_DEVELOPER_PRINCIPAL_ID=
azd env set NEXA_ZONE=us
azd env set NEXA_CAPACITY_CAP=10
azd env get-values
```

The third `set` line stays empty on purpose: setup gave you that role already. Read the list that the last command prints. Then
preview and provision:

```bash
azd provision --preview -e dev-us
azd provision -e dev-us
```

Then look at the result in the [Foundry portal](https://ai.azure.com). On the home page, at the top left, click the name of your project.
Beside your lab's own project, is there one project per agent? Open the one for the disruption agent, and click **Models**, in the
menu. The mini is there, too: a deployment belongs to the resource, so every project can use it.

> [!WARNING]
> Don't create production environments in your lab. azd suggests the newest one as the default. If you accept, the next
> `azd provision` uses it, without your cap. Your comment in `azure.yaml` is enough.

### 8.4 Let the pipeline do it

The pipeline signs in the way it did in Lab 3.3, with the same identity and the same variables on GitHub. If you removed the identity,
do sections 4 and 5 of Lab 3.3 again, in the root of your fork and not in `projects/p1`. If your lab is new since then, check that the
variable `AZURE_FOUNDRY_NAME` still holds its name.

Your workflow runs on GitHub when you push. That's section 10.

## 9. Your one page

Write `projects/p1/blueprint.md` for someone who has two minutes:

1. **The answer**, in the first two lines: does the cap hold, and what sets the size?
2. **The five questions**, one line each.
3. **One chart**: the monthly bill for all twelve months, bars from zero, the cap as a line. `matplotlib` is in your environment. Save
   the picture in `projects/p1`, and put it on the page.
4. **What you assumed**, in plain words, and what your bill leaves out.
5. **What you need** from the Chief Technology Officer.

How you got there goes behind it: the script is your proof.

## 10. Push and check the box

In the root of your fork (`cd ../..` from `projects/p1`), check what goes up. `Datasets/` must not be there:

```bash
git add projects/p1 .github/workflows/p1-platform.yml
git status
```

Then commit and push:

```bash
git commit -m "Project 1: Nexa Air's Foundry platform blueprint"
git push
```

Open **Actions** on GitHub, then your workflow, then the run. Read the preview step before the provision step. The job can take
two minutes, or more than ten. Leave your lab alone until it's done. The first run deploys again, even after section 8.3, because the
pipeline uses its own azd environment, `ci`. If a later run says `Skipped: Didn't find new changes.`, that's fine: an earlier run of this
pipeline already deployed the same files and values.

Last, go to Lesson P1.2 and check the box **I've pushed my notebook**. That opens the solution and the story for the Chief Technology
Officer. Projects aren't graded. This one is yours, for your portfolio.

## 11. Clean up

When the pipeline is done, clean up your lab, in the root of your fork. This deletes the whole group `rg-ai103-lab` without asking:

```bash
python labs/lab_env.py cleanup
```

Wait for the last line, `nothing left from the labs`.

> [!WARNING]
> Don't clean up with `azd down`. It deletes the whole group too, not only what this project made, and it doesn't purge the
> Foundry resource unless you say so. Then the name isn't free for your next lab.

The pipeline's identity stays, in its own group. While your lab is gone, don't push a change to a file that your `paths:` line names: the
pipeline would start and fail. To remove the identity, follow Lab 3.3, section 8. If you want to switch on the evaluation gate in Lab 4.5, keep it: that lab
uses the same pipeline.

## 12. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `Step ... isn't written yet` | That's the starter. Write the parts marked `TODO` for that step |
| 2 | `HTTP 404` from the probe | `DEPLOYMENT` isn't the name of a deployment in your lab. If you've just made it, wait five minutes |
| 3 | `HTTP 401` or `HTTP 403` from the probe | Run `az login` again. If setup is only minutes old, your role isn't active yet: wait up to ten minutes |
| 4 | `BCP` and a number from `az bicep build` | The message names the line. Red marks in VS Code show it too, if you have the Bicep extension |
| 5 | `InsufficientQuota` | The message names the model. Is your cap set? `azd env get-values` shows it. For the image model, see section 8.2 |
| 6 | `RequestConflict` | Two operations at once. Check `@batchSize(1)` and `dependsOn` in your Bicep file, wait a minute, and provision again |
| 7 | `RoleAssignmentExists` | Run `azd env set AZURE_DEVELOPER_PRINCIPAL_ID=` with nothing after the sign, then provision again |
| 8 | `715-123420`, "unusual activity" | Fraud protection. Wait some hours. See Lab 3.3, section 9, row 4 |
| 9 | `environment already exists` | Run `azd env select dev-us`, then the `azd env set` lines |
| 10 | azd asks for `zone` or `capacityCap` | The value is missing in your environment or in `main.parameters.json`. Stop with Ctrl-C and add it |
| 11 | You pushed, but there's no run | The `paths:` line doesn't name a file you changed, or Actions is off |
| 12 | The job is skipped | The variable `AZURE_CLIENT_ID` is missing. See Lab 3.3, section 5.3 |
| 13 | The wrong platform changes | The job works in the root of your fork, not in `./projects/p1` |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
