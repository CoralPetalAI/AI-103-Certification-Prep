<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 4.6: The Web App

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 4.6

Give your project a connection, see what the SDK knows about it, and put this module's work behind a web address. Then add a route of
your own. Everything runs on your computer, except the model and the project.

| # | Section | Lesson |
|---|---|---|
| 1 | [What it costs](#1-what-it-costs) | 4.6.4, 4.6.6 |
| 2 | [Before you start](#2-before-you-start) | 1.4, 1.5, 4.1 |
| 3 | [Connect Application Insights](#3-connect-application-insights) | 4.6.4 |
| 4 | [Run the SDK tour](#4-run-the-sdk-tour) | 4.6.3, 4.6.4 |
| 5 | [Start the web app](#5-start-the-web-app) | 4.6.3, 4.6.6 |
| 6 | [Call its three routes](#6-call-its-three-routes) | 4.6.6 |
| 7 | [Add a route of your own](#7-add-a-route-of-your-own) | 4.6.6, 4.2.4 |
| 8 | [Optional: keep a copy of every answer](#8-optional-keep-a-copy-of-every-answer) | 4.6.4, 4.6.7 |
| 9 | [Clean up](#9-clean-up) | 1.4.8 |
| 10 | [If something goes wrong](#10-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of sections 2 to 8 on December 23, 2026, on a Mac, in a new lab, with a search service for `/policy` and the
> real model for `/sorting`. Still untested: an old workspace that comes back, and the portal steps of section 10.1. The cleanup
> at the end and the portal steps of sections 3 and 8 weren't part of this run.

## 1. What it costs

| # | What | Price | When you pay |
|---|---|---|---|
| 1 | Application Insights and its workspace | $0 for this lab | By the gigabyte of logs. The first 5 GB each month are free, and this lab sends next to nothing |
| 2 | A rebooking question on the mini | About $0.004 | Each time you call `/rebooking` |
| 3 | A policy question on the mini | Less than $0.002 | Each time `/policy` answers |
| 4 | The search service, optional | $0.101 an hour | From creation until you delete it. Only for `/policy` |
| 5 | Blob storage, optional | $0.0184 a gigabyte for a month | Only for section 8. A few saved answers cost less than a cent |

The prices are Microsoft's list prices for East US 2, from December 2026.

## 2. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `lesson_4_6_sdk_tour.py` and `lesson_4_6_web_app.py` in `notebooks/`. If they aren't in your fork yet, open your fork on
  GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- The scripts of Labs 4.2, 4.3 and 4.4, in the same folder. The app loads them.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Then set up your lab in Azure. If it's still there from an earlier lab, with the mini in it, go to the endpoint variable. Setup
can take 15 minutes or more when Azure is slow:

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

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 4.6 - The Web App.md` in your fork.

## 3. Connect Application Insights

Both scripts ask your project for its Application Insights connection. Setup doesn't make one, so you do it here. The commands are the same
on Windows and on a Mac, and everything goes into the group `rg-ai103-lab`, where cleanup finds it.

First, a workspace that will hold the logs:

```bash
az monitor log-analytics workspace create -g rg-ai103-lab -n <name>-logs -l eastus2 --tags program=AI-103 purpose=lab
```

Did you do this lab before, and clean up less than 14 days ago? Then this brings your old workspace back, with its logs. That's fine.

Then Application Insights itself. If the CLI asks to install the extension `application-insights`, type `Y`. The answer would hold the
connection string, so `--output none` keeps it off your screen:

```bash
az monitor app-insights component create -g rg-ai103-lab -a <name>-insights -l eastus2 --workspace <name>-logs --kind web --application-type web --tags program=AI-103 purpose=lab --output none
```

Now the connection. The first half of this command reads the resource's ID and its connection string. The second half hands both to your
project, with a plain request to Azure, because the CLI has no command of its own for this type of connection. Your `<name>` goes in
twice:

```bash
az monitor app-insights component show -g rg-ai103-lab -a <name>-insights --query "{properties: {category: 'AppInsights', target: id, authType: 'ApiKey', credentials: {key: connectionString}, metadata: {ApiType: 'Azure', ResourceId: id}}}" --output json | az rest --method put --url "/subscriptions/{subscriptionId}/resourceGroups/rg-ai103-lab/providers/Microsoft.CognitiveServices/accounts/<name>/projects/nexa-air-lab/connections/app-insights?api-version=2025-10-01-preview" --body "@-" --output none
```

Leave `{subscriptionId}` as it is: the CLI fills it in. The connection string goes straight from one half to the other. It never
shows up on your screen, and it isn't in any file. When the command works, it prints nothing.

Check it:

```bash
az cognitiveservices account project connection list -g rg-ai103-lab -n <name> --project-name nexa-air-lab --query "[].{name:name, category:properties.category, default:properties.isDefault}" --output table
```

Look for a line with the category `AppInsights`, and `True` under `Default`. Its name is `app-insights`. If the line isn't there, see row 3
of section 10.

### See it in the portal

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Manage**, at the top, then
   **Project details**, then the tab **Connections**. Each line is one resource your project knows how to reach.
2. Find the line `app-insights`. That's the one your scripts ask for.

## 4. Run the SDK tour

```bash
python notebooks/lesson_4_6_sdk_tour.py --save sdk_tour.json
```

It only reads. With one deployment and one connection, the end looks like this:

```text
deployment gpt-5.4-mini: gpt-5.4-mini 2026-03-17, DataZoneStandard
connection app-insights: AppInsights (default)
Application Insights connection string received: True
```

If the line of your deployment is missing, the deployment is only a minute old: run the command again. The script gets the string
from the project, and tells you only that it got it. Above these lines are the operation groups of the project client. Pick one
that you haven't used yet. I would use ____________________ to ________________________________.

## 5. Start the web app

```bash
uvicorn notebooks.lesson_4_6_web_app:app --port 8040
```

Wait for `Application startup complete.` Now this window belongs to the app: it shows every request, and every error. `Ctrl+C` stops it.
The app has no sign-in of its own, and that's fine here, because only your computer can reach it.

While it runs, open the script and find `lifespan()`. How often does the app sign in? What does it do before `yield`, and what after?

Open a **second terminal window** in the root of your fork, and switch your environment on there too. It doesn't need the variables.

## 6. Call its three routes

In the video we use `curl`. In PowerShell, its quotes get in the way, so these commands use Python, and work everywhere. Health first:

```bash
python -c "import requests; r = requests.get('http://localhost:8040/health'); print(r.status_code, r.text)"
```

```text
200 {"status":"ok","deployment":"gpt-5.4-mini","telemetry_connection_found":true,"policy_search":false}
```

Then the traveler with the canceled flight. It takes about 15 seconds:

```bash
python -c "import requests; r = requests.post('http://localhost:8040/rebooking', json={'question': 'Booking X2CJLY, last name Hill. My flight today was canceled. What is the soonest you can get me to Columbus?'}); print(r.status_code, r.text)"
```

It's the flow of Lab 4.4, so if you've changed that script, your function and your rule are in here too. Now the policy question:

```bash
python -c "import requests; r = requests.post('http://localhost:8040/policy', json={'question': 'Is the first checked bag free on a Main fare to Paris?'}); print(r.status_code, r.text)"
```

Without a search service, the app says what's missing, and that's what you want to see:

```text
503 {"detail":"policy search isn't configured: set SEARCH_ENDPOINT (Lesson 4.3)"}
```

| # | Route | Status code | What came back |
|---|---|---|---|
| 1 | `/health` | ________ | ________________________________ |
| 2 | `/rebooking` | ________ | ________________________________ |
| 3 | `/policy` | ________ | ________________________________________________ |

You can also open `http://localhost:8040/docs` in your browser. FastAPI builds that page from your routes, and you can call them there.

**Do you want a real policy answer?** Then you need the search service and the index of Lab 4.3. If you don't have them anymore, do its
sections 3 and 4 again. Stop the app with `Ctrl+C`, set the variable in the app's window, and start it again:

**Windows**

```powershell
$env:SEARCH_ENDPOINT = "https://<name>-search.search.windows.net"
```

**Mac and Linux**

```bash
export SEARCH_ENDPOINT="https://<name>-search.search.windows.net"
```

Health should now say `"policy_search":true`. Ask the policy question again, and read the whole answer, not only its first word:
section 5 of Lab 4.3 says why. The search service bills by the hour, so delete it today, with section 8 of Lab 4.3.

## 7. Add a route of your own

Lab 4.2 sorted twenty messages into fields. As a route, that sorting can serve every advisor. Open `notebooks/lesson_4_6_web_app.py`, and
load the script of Lab 4.2, right under the line that starts with `rag = _load`:

```python
sorter = _load("model_calls", HERE / "lesson_4_2_model_calls.py")
```

Then put the route at the very end of the file:

```python
@app.post("/sorting")
def sorting(q: Question):
    r = state["client"].responses.create(
        model=DEPLOYMENT, instructions=sorter.INSTRUCTIONS, input=q.question,
        reasoning={"effort": "none"},
        text={"format": {"type": "json_schema", "name": "traveler_message", "strict": True,
                         "schema": sorter.SCHEMA}})
    return keep("sorting", q.question, json.loads(r.output_text))
```

It uses the client that the app made when it started, and the instructions and the schema of Lab 4.2. Nothing is copied. Before you call it,
write down what you expect for this message. The topics to choose from are in `TOPICS`, in the script of Lab 4.2:

```text
Booking X2CJLY, last name Hill. My flight today was canceled.
```

| # | Field | I expect | I got |
|---|---|---|---|
| 1 | `topic` | ________________________________ | ________________________________ |
| 2 | `flight_number` | ____________________ | ____________________ |
| 3 | `booking_reference` | ____________________ | ____________________ |
| 4 | `language` | ____________________ | ____________________ |

Stop the app, start it again, and call your route:

```bash
python -c "import requests; r = requests.post('http://localhost:8040/sorting', json={'question': 'Booking X2CJLY, last name Hill. My flight today was canceled.'}); print(r.status_code, r.text)"
```

The message names no flight, so `flight_number` should be `null`. Then try one that's all yours. A route doesn't need a model: `flow.tools_mod.get_flight_status(297, "2026-12-22")` gives you a flight's status
from the data, for free. What should your route answer when the flight doesn't exist?

My route is ____________________, and it returns ________________________________.

## 8. Optional: keep a copy of every answer

In the lesson, the app keeps its answers in Blob storage, through a second connection. This one is keyless. Storage names can't have a
hyphen, so take your `<name>` without it, for example `ai103lab1234abcd`. That's `<your-storage>` below.

Create the storage account with its keys off, the container, and a role for you. The first command may warn that TLS1_0 and TLS1_1
are retired. Yours asks for TLS1_2, so that's fine:

```bash
az storage account create -g rg-ai103-lab -n <your-storage> -l eastus2 --sku Standard_LRS --kind StorageV2 --min-tls-version TLS1_2 --allow-blob-public-access false --allow-shared-key-access false --tags program=AI-103 purpose=lab
```

```bash
az storage container-rm create -g rg-ai103-lab --storage-account <your-storage> -n answers
```

```bash
az role assignment create --assignee $(az ad signed-in-user show --query id --output tsv) --role "Storage Blob Data Contributor" --scope $(az storage account show -g rg-ai103-lab -n <your-storage> --query id --output tsv)
```

Open `notebooks/connection.json`, the file you saw in the lesson. Replace `<your-storage>` in both places, save it, and make the connection:

```bash
az cognitiveservices account project connection create -g rg-ai103-lab -n <name> --project-name nexa-air-lab --connection-name nexa-blob --file notebooks/connection.json
```

The connection says where. The role says who: you, because on your computer the app runs with your sign-in. The role can take up to ten
minutes to work.

Stop the app, set its last variable in the app's window, and start it again:

**Windows**

```powershell
$env:ANSWERS_CONNECTION = "nexa-blob"
```

**Mac and Linux**

```bash
export ANSWERS_CONNECTION="nexa-blob"
```

Send the rebooking question of section 6 once more. The reply now ends with `kept_as` and a name. Put that name in here, and read the copy:

```bash
az storage blob download --account-name <your-storage> --container-name answers --name "<kept_as>" --file kept_answer.json --auth-mode login --output none
```

Open `kept_answer.json`. Which three things in it would you need, if a traveler complained about this answer?

### Find the copy in the Azure portal

1. Open [portal.azure.com](https://portal.azure.com) and sign in with the same account. On its home page, click **Resource groups**,
   then `rg-ai103-lab`, then your storage account, `<your-storage>`.
2. In its menu, open **Data storage**, click **Containers**, then open `answers`. Does the portal say that you don't have permission?
   The account's keys are off, so the portal needs your role: click **Switch to Microsoft Entra user account**.
3. There's one folder for each day, by UTC. Open today's. There's one file for each answer. Open the one that `kept_as` named.
   Is it the same as your `kept_answer.json`?

## 9. Clean up

Stop the app with `Ctrl+C`. If you have a search service, delete it today, with section 8 of Lab 4.3.

This is the last lab of the module, so clean up everything now. Cleanup deletes the whole group `rg-ai103-lab` without asking: the project with its connections, Application
Insights, its workspace, the storage account, and a search service that's still in it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 10. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, a sign-in error, `Connection error`, or `Failed to resolve` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ValueError: No default connection found` | Your project has no Application Insights connection yet. See section 3 |
| 3 | The long command of section 3 fails, or the list shows no `AppInsights` | Check your `<name>` in both halves, and run it again. If the first half finds no resource, the second has nothing to send. Still no such line in the list? Use the portal: section 10.1 |
| 4 | `name is already in use`, from the workspace command | For 14 days after a cleanup, the name comes back only in the region it had. Use `-l eastus2`, as printed. Or take a new name, such as `<name>-logs2`, in this command and the next one |
| 5 | `StopIteration` when the app starts | The script of Lab 4.3 or Lab 4.4 isn't in `notebooks/`. Never had it? Sync your fork, as in section 2. Renamed or deleted it? `git status` names it. Run `git restore` with that path, in the root of your fork |
| 6 | `address already in use`, or error 10048 on Windows | Stop the other program on port 8040, perhaps an older app. Or use `--port 8041`, here and in the calls |
| 7 | `ConnectionError` in the second window | The app isn't running. Look at its window |
| 8 | `500 Internal Server Error` | The real error is in the app's window, in its last lines. 404: the deployment is missing or only minutes old. 401 or 403: a role isn't active yet |
| 9 | `422` and `Field required` | The app expects JSON with a field called `question` |
| 10 | `503` from `/policy`, though you have a search service | `SEARCH_ENDPOINT` must be set in the app's window, before the app starts |
| 11 | `StorageAccountAlreadyTaken` | Somebody has that name. Add a digit, and use the new name in every command and in `connection.json` |
| 12 | `AuthorizationPermissionMismatch` | Your storage role isn't active yet. Wait up to ten minutes, and try again |
| 13 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 14 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

### 10.1 Connect Application Insights in the portal

You need this only for row 3. We haven't clicked through these steps yet, so names may differ:

1. In the Foundry portal, on your project's home page, click **Traces**, in the menu. A project without a connection tells you there:
   create or connect an App Insights resource.
2. Click **Connect**, choose `<name>-insights`, and click **Connect**. There's a second way: **Manage**, **Project details**, the tab
   **Connections**, **Add connection**, **Application Insights**.
3. Run the list command of section 3 again, and look for the category `AppInsights`. The connection may have another name now. That's
   fine, because the scripts look for its category.
4. Still no such line? Then stop here, because sections 4 to 8 need it. Clean up with section 9, and ask the Petal Agent or your
   instructor.

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
