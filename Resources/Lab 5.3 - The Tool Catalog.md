<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 5.3: The Tool Catalog

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 5.3

Trim an API's description for an agent, run an MCP server, read a scanned form, and give the agent a function of your own. Two optional
extras let Foundry run the tools itself: the API and its MCP server in Azure, and your policy index from Lesson 4.3.

| # | Section | Lesson |
|---|---|---|
| 1 | [What it costs](#1-what-it-costs) | 5.3.7, 5.3.11 |
| 2 | [Before you start](#2-before-you-start) | 1.4, 1.5, 4.1 |
| 3 | [Trim the spec](#3-trim-the-spec) | 5.3.4 |
| 4 | [Run the MCP server and a client](#4-run-the-mcp-server-and-a-client) | 5.3.5 |
| 5 | [Read a claim form](#5-read-a-claim-form) | 5.3.7 |
| 6 | [Add the local_time function](#6-add-the-local_time-function) | 5.3.8 |
| 7 | [Optional: the service-side tools](#7-optional-the-service-side-tools) | 5.3.4, 5.3.5 |
| 8 | [Optional: your Lesson 4.3 index](#8-optional-your-lesson-43-index) | 5.3.6 |
| 9 | [Clean up](#9-clean-up) | 1.4.8 |
| 10 | [If something goes wrong](#10-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran sections 3 to 6 on December 19, 2026, on a Mac, in a project of our own. On December 23, we ran your corrected `local_time()`
> and sections 7 and 8, with the commands as they stand here, from a clean copy of these files. The steps in the portal weren't part of
> those runs, and we haven't run anything on Windows or Linux.

## 1. What it costs

| # | Part | Price | Until when |
|---|---|---|---|
| 1 | Sections 3 to 6 | Less than one cent for the mini. One cent for two scanned pages ($5.00 per 1,000 pages). Less than a third of a cent for each search of the policies, as in Lab 5.2 | You delete the store in section 6 |
| 2 | Section 7, optional | $0.17 a day for a small registry. The app costs nothing while nobody calls it. Less than one cent for the mini | `azd down`, in section 7.6 |
| 3 | Section 8, optional | **$0.101 an hour** for the search service, about $2.40 a day. Less than one cent for the models | You delete the service in section 8 |

The helper you make in section 4 costs a cent or two more: a few calls to your mini. Microsoft's server is free.

Do the two extras only if you have the time to take them down on the same day.

## 2. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_5_3_tool_catalog.py`, the file `nexa_air_mcp.py`, and the folder `deploy`. Not in your fork yet? Open your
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

Now the booking API. Is it still running from an earlier lab? Then you're ready.

Open a **second terminal window** in the root of your fork, switch your environment on there too, and start the API:

```bash
python -m nexa_air_api
```

It prints nothing, and that's right: from now on, this window belongs to the API. `Ctrl+C` stops it. Leave it open, and do the rest of
the lab in your first window.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 5.3 - The Tool Catalog.md` in your fork.

## 3. Trim the spec

This reads the API's own description, and keeps the operations that only read. It needs no Azure:

```bash
python notebooks/lesson_5_3_tool_catalog.py openapi --save nexa_air_openapi.json
```

```text
4 operations: get_flight_status, find_flights, get_booking, get_booking_options
```

And this is everything the API offers:

```bash
python -c "import requests; s = requests.get('http://127.0.0.1:8050/openapi.json').json(); print([op['operationId'] for m in s['paths'].values() for op in m.values()])"
```

Pick one that isn't in the trimmed spec. What could go wrong if the agent had it?

With ____________________, it could ________________________________________.

Now print the two tools that a Foundry agent would get, the OpenAPI tool and the MCP tool. It only prints them:

```bash
python notebooks/lesson_5_3_tool_catalog.py service-tools
```

The first one is cut off after 1,200 characters. In the MCP tool, find the list of tools the agent may use, and the one that needs a
person's approval.

## 4. Run the MCP server and a client

One command does both. It starts the MCP server on your computer, on port 8051, and connects a client to it. The client lists the
tools and calls one. Then the server stops again:

```bash
python notebooks/lesson_5_3_tool_catalog.py mcp-local --save mcp_local.json
```

You get two lines: the names of 5 tools, and the status of Nexa Air 297. The API has the same answer, because the server only passes the
question on.

Now ask for a flight that doesn't exist. In `mcp_local()`, find `"flight_number": 297`. It's there twice: in the call, and in the record of
it. Change both to `9999`, and run the command again. What does an agent get to read when a look-up fails?

It gets ________________________________________________________________.

Set both back to 297. Then open `nexa_air_mcp.py`, and look at `request_approval()`. Who fills in `requested_by`?

### Connect Microsoft's server in the portal

Your own server runs on your computer, and Foundry can't call it there. So for a first try in the portal, take one that's already on the
internet. Microsoft Learn has a public MCP server for its documentation. It's free, and it needs no key.

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Agents**, then **New agent**, then
   **Build an agent**.
2. Replace the name that's there with `nexa-docs-helper`, leave the mode on **Text**, and click **Create agent and open playground**. It's a
   helper for your team, not for travelers.
3. Two steps first, as in Lab 5.1. Under **Model**, choose `gpt-5.4-mini` instead of `model-router`. And under **Tools**, remove **Web
   search**, so that this helper can only look things up on that server.
4. Into the box **Instructions**, paste:

   ```text
   You help our own developers with questions about Microsoft Foundry. Always look the answer up in Microsoft Learn first, and name the page. Keep it short.
   ```

5. Under **Tools**, click **Add**, then **Add tools**. In the window **Select a tool**, open the tab **Custom**, click **Model Context
   Protocol (MCP)**, then **Create**.
6. Fill in the form, and click **Connect**:

   | # | Field | What to enter |
   |---|---|---|
   | 1 | **Name** | `microsoft-learn` |
   | 2 | **Remote MCP Server endpoint** | `https://learn.microsoft.com/api/mcp` |
   | 3 | **Authentication** | **Unauthenticated** |

7. The server is now under **Tools**. Click **Save**.
8. At the top right of the chat, open **Metrics**, and clear every evaluator. They're on by default, and their scores cost
   tokens.
9. Send this message:

   ```text
   How do I delete a vector store in Foundry Agent Service?
   ```

10. The agent stops, and asks you first. Read which tool it wants to call, and what it wants to send. Then click **Approve**, and
    **Approve once** in its menu. It may ask more than once.
11. Which page does the answer name? Open it on Microsoft Learn, and check. If it names none, ask: `Which page is that from?`

It asked for the tool ________________________________, with ________________________________.

Your question goes to the server, so never send anything private to one that isn't yours. Lab 5.5 uses this helper once more. If you
clean up before then, the cleanup deletes it: build it again with steps 1 to 7.

## 5. Read a claim form

Open the scan first: `Datasets/documents/claims/PK-006/form.png`. Now let Content Understanding read it. It needs no model deployment:

```bash
python notebooks/lesson_5_3_tool_catalog.py claim-form --save claim_form.json
```

Compare its text with the scan, line by line. Which values would you check by hand before you pay this claim?

I would check ________________________________________________________________.

Then the same analyzer as a tool. A small agent for the claims team calls it, and answers a question about the claim:

```bash
python notebooks/lesson_5_3_tool_catalog.py claim-agent --save claim_agent_run.json
```

Did the agent point out what looks misread? What in the script makes it do that, or not? Look at this command's part of `main()`.

## 6. Add the local_time function

The function is in the script, and so is its description for the model, `LOCAL_TIME`. Try the function before any model does:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); from lesson_5_3_tool_catalog import local_time; print(local_time('2026-12-22T21:25Z', 'RIC'))"
```

```text
{'airport': 'RIC', 'city': 'Richmond', 'time_zone': 'America/New_York', 'local_time': '2026-12-22 16:25', 'utc_offset': '-0500'}
```

Now a trap. Run it again without the `Z` in the time, as a model might send it. You get a time, and no error. Is it the right one? Python
takes a time without a zone as your computer's own time. So the answer is wrong, unless your computer runs on UTC. A traveler would
read it, and miss a flight.

Fix it in `local_time()`. This line works out the time:

```python
    t = datetime.fromisoformat(utc_time.replace("Z", "+00:00")).astimezone(ZoneInfo(tz))
```

Put these three in its place:

```python
    t = datetime.fromisoformat(utc_time.replace("Z", "+00:00"))
    t = t if t.tzinfo else t.replace(tzinfo=ZoneInfo("UTC"))  # no Z? It's still UTC
    t = t.astimezone(ZoneInfo(tz))
```

Save the file, and try both again. With the `Z` and without it, Richmond must say 16:25.

Now give the function to the agent. The new version keeps its policy search, so it needs the vector store that you deleted at the end of
Lab 5.2. Build it again:

```bash
python notebooks/lesson_5_2_policy_agent.py build-store --save store.json
```

```bash
python notebooks/lesson_5_3_tool_catalog.py local-time --store store.json --save local_time_run.json
```

The traveler asks when Nexa Air 305 leaves Richmond, in local time. Check three things:

| # | What to check | Your run |
|---|---|---|
| 1 | The functions it called, in their order | ________________________________________________ |
| 2 | The local time in the reply. Is it the same as yours? | ________________________________________________ |
| 3 | What else does the traveler learn about the flight? | ________________________________________________ |

Delete the store again:

```bash
python notebooks/lesson_5_2_policy_agent.py delete-store --store store.json
```

That's the lab. Go on with the extras, or go to section 9 and clean up.

## 7. Optional: the service-side tools

So far your code ran every tool. Now Foundry calls the API and the MCP server itself. It can't reach your computer, so both go into a
container in your Azure, behind one address and one key.

> [!IMPORTANT]
> `azd down` deletes the **whole resource group**. So this app gets a new group of its own, `rg-nexa-air-tools`, and never goes into
> `rg-ai103-lab`. Run every `azd` command of this lab in the folder `deploy`, or with `--cwd deploy`. In the root of your fork, azd takes the project of Lab
> 3.3 instead, and that one belongs to your lab group. Never add `--force` or `--no-prompt`: they can skip the question that saves you.

Is your subscription still on Azure's free credits? Microsoft has paused the builds in Container Registry for them, so `azd up` may stop at
the build. Then skip this section: you've seen both tools in section 3.

### 7.1 Deploy the app

You need azd (Lab 3.3, section 4). This lets it use your Azure CLI sign-in, and prints your subscription ID:

```bash
azd config set auth.useAzCliAuth true
az account show --query id --output tsv
```

Go into the folder `deploy`, create an azd environment, and make a key. These lines work on Windows and on a Mac:

```bash
cd deploy
azd env new nexa-air-tools --subscription <subscription-id> --location eastus2
azd env set NEXA_AIR_KEY "$(python -c 'import secrets; print(secrets.token_hex(24))')"
```

azd keeps the key in `deploy/.azure`, which stays out of Git. Now deploy:

```bash
azd up
```

azd says `Pick a resource group to use:`. **Choose the first line, `1. Create a new resource group`.** Then it asks for a name, and
`rg-nexa-air-tools` is already filled in. Press Enter to keep it.

Now it creates a registry, an identity, an environment and the app, builds the image in Azure, and starts it. Ours took three and a half
minutes. Only the 16 files that the image needs are uploaded: the file `.dockerignore` in the
root of your fork holds everything else back, a `.env` with your keys too.

### 7.2 Check the address

```bash
azd env get-value NEXA_AIR_TOOLS_URL
```

This is your app's address. Ask it if it's well. Right after `azd up`, ours answered at once. Later the first answer can take a minute,
because the app sleeps while nobody calls it:

```bash
python -c "import requests; print(requests.get('<address>/health', timeout=120).text)"
```

Then ask for a flight. You send no key, so the answer must be an error:

```bash
python -c "import requests; print(requests.get('<address>/flights/297', params={'date': '2026-12-22'}, timeout=120).text)"
```

```text
{"error":"missing or wrong x-api-key"}
```

### 7.3 Make the two connections

Each tool gets the key from a connection in your Foundry project. Go back to the root of your fork, and copy the two templates into a
folder **outside** your fork, because your key goes into them:

```bash
cd ..
mkdir ../nexa-air-connections
cp deploy/openapi_connection.json ../nexa-air-connections
cp deploy/mcp_connection.json ../nexa-air-connections
```

Open both copies in your editor. Put your address in place of `https://<your-container-app>.azurecontainerapps.io`, and leave the `/mcp` at the
end of the second one. Put your key in place of `<your NEXA_AIR_KEY>`. This prints the key:

```bash
azd env get-value NEXA_AIR_KEY --cwd deploy
```

Now hand them to your project. The CLI's own command can't make this type of connection, so these are two plain requests to Azure. Put your
`<name>` in, and leave `{subscriptionId}` as it is:

```bash
az rest --method put --url "/subscriptions/{subscriptionId}/resourceGroups/rg-ai103-lab/providers/Microsoft.CognitiveServices/accounts/<name>/projects/nexa-air-lab/connections/nexa-air-api?api-version=2025-10-01-preview" --body "@../nexa-air-connections/openapi_connection.json" --output none
```

```bash
az rest --method put --url "/subscriptions/{subscriptionId}/resourceGroups/rg-ai103-lab/providers/Microsoft.CognitiveServices/accounts/<name>/projects/nexa-air-lab/connections/nexa-air-mcp?api-version=2025-10-01-preview" --body "@../nexa-air-connections/mcp_connection.json" --output none
```

Check them. You should see both names, each with your address:

```bash
az cognitiveservices account project connection list -g rg-ai103-lab -n <name> --project-name nexa-air-lab --query "[].{name:name, target:properties.target}" --output table
```

### 7.4 Let the service call your tools

First the API, as an OpenAPI tool:

```bash
python notebooks/lesson_5_3_tool_catalog.py openapi-agent --url <address> --connection nexa-air-api --save openapi_run.json
```

Does the reply only say that it will check, with nothing but `message` in the brackets? Then the agent didn't call the tool. Run it
again: that happened in one of our six runs.

Then the MCP server. The traveler picks a flight, and the run stops for an approval. In the script, `approve()` always says yes. Make
it ask you: replace its last line, `return True`, with this one:

```python
                    return input("Approve? Type y or n: ") == "y"
```

```bash
python notebooks/lesson_5_3_tool_catalog.py mcp-agent --url <address> --connection nexa-air-mcp --save mcp_run.json
```

Run it twice, once with `y` and once with `n`. If it asks a second time, give the same answer again. Under each message, you see what
the service did. After the run with `y`, open `mcp_run.json`, because the next run replaces it, and find the answer of
`request_approval`: what's the status of the approval? And with `n`, what does the agent tell the traveler? Is it true?

With `y`: ____________________. With `n`: ________________________________________________.

### 7.5 Did you deploy again?

A new environment can get a new address. The agents send their calls to the address in the connection, whatever the code says. So after
every new `azd up`, compare `azd env get-value NEXA_AIR_TOOLS_URL --cwd deploy` with the list of section 7.3. Are they different? Correct both
files, and run the two `az rest` commands again.

### 7.6 Take it down

First the two connections, because `azd down` doesn't know them. If you haven't made them, or your lab is already gone, skip these two
commands:

```bash
az cognitiveservices account project connection delete -g rg-ai103-lab -n <name> --project-name nexa-air-lab --connection-name nexa-air-api
az cognitiveservices account project connection delete -g rg-ai103-lab -n <name> --project-name nexa-air-lab --connection-name nexa-air-mcp
```

Now look at what `azd down` would delete. Go into the folder `deploy`, and print the group's name and everything in it. This only reads:

```bash
cd deploy
azd env get-value AZURE_RESOURCE_GROUP
az resource list -g rg-nexa-air-tools --query "[].type" --output tsv
```

The first answer must be `rg-nexa-air-tools`. The list must have four lines: a registry, an identity, an environment and an app. **Is the name
`rg-ai103-lab`, or is there a line with `CognitiveServices`? Then stop, and don't run `azd down`.** See row 9 of section 10.

If all is well, delete it:

```bash
azd down
```

azd prints the group's name and three of your four resources, without the identity. Then it says `Total resources to delete: 5`: all
four, and the group itself. Read the name once more. The question at the end has No as its answer if you only press Enter, so type `y`.

The app and the registry go quickly. The Container Apps environment goes last, and takes much longer: `azd down` took about 25 minutes
in both our runs on December 23. Leave the window open until its last line says `SUCCESS: Your application was removed from Azure`.
Then this must print `false`:

```bash
az group exists -n rg-nexa-air-tools
```

Go back to the root of your fork with `cd ..`. Then delete the folder `nexa-air-connections`, next to your fork, by hand: your key is
still in it.

## 8. Optional: your Lesson 4.3 index

You need the index of Lab 4.3 and its search service. You deleted both that day, so build them again: do sections 3 and 4 of Lab 4.3, and come
back. **From then on, the service costs $0.101 an hour.**

**Step 1, two roles.** This time it's not you who searches, but Foundry. It signs in to the search service with the identity of your
project, so that identity needs the same two roles as you. Some of Microsoft's pages name the identity of your Foundry resource
instead. We tried each one alone: with the roles on the resource, the search was refused, and with the roles on the project, it worked.
Run these one after the other:

```bash
az role assignment create --assignee-object-id $(az cognitiveservices account project show -g rg-ai103-lab -n <name> --project-name nexa-air-lab --query identity.principalId --output tsv) --assignee-principal-type ServicePrincipal --role "Search Index Data Contributor" --scope $(az search service show -g rg-ai103-lab -n <name>-search --query id --output tsv)
```

```bash
az role assignment create --assignee-object-id $(az cognitiveservices account project show -g rg-ai103-lab -n <name> --project-name nexa-air-lab --query identity.principalId --output tsv) --assignee-principal-type ServicePrincipal --role "Search Service Contributor" --scope $(az search service show -g rg-ai103-lab -n <name>-search --query id --output tsv)
```

**Step 2, the connection.** Save this as `search_connection.json` in the root of your fork, with your `<name>` in it. There's no key in
it, so it may stay there:

```json
{
  "properties": {
    "category": "CognitiveSearch",
    "target": "https://<name>-search.search.windows.net",
    "authType": "AAD"
  }
}
```

```bash
az rest --method put --url "/subscriptions/{subscriptionId}/resourceGroups/rg-ai103-lab/providers/Microsoft.CognitiveServices/accounts/<name>/projects/nexa-air-lab/connections/nexa-policy-search?api-version=2025-10-01-preview" --body "@search_connection.json" --output none
```

**Step 3, the agent.** Roles can take up to ten minutes to work. Then ask:

```bash
python notebooks/lesson_5_3_tool_catalog.py search-agent --connection nexa-policy-search --save search_run.json
```

It prints the chunks that the search returned, the ones the reply cites, and the reply. This is the refund question of Lab 5.2, in other
words. Compare the two answers: the source, the length, and what each says about taxes and fees.

The difference: ________________________________________________________________

**Step 4, delete it today.** First the connection:

```bash
az cognitiveservices account project connection delete -g rg-ai103-lab -n <name> --project-name nexa-air-lab --connection-name nexa-policy-search
```

Then the index and the service, as in section 8 of Lab 4.3: list the services, delete yours by its full ID, and list them again. The
two roles go with it.

## 9. Clean up

Did you start section 7 or 8, and stop halfway? Do its last step first. The registry of section 7 is in a group of its own, and
cleanup doesn't delete it.

Stop the API with `Ctrl+C` in its window. Are you doing another lab of this module today? Then keep the lab and its mini, which costs
nothing while it's idle. Clean up at the end of the last lab you do.

Your helper from section 4 can stay, too. It costs nothing while nobody asks it anything, and the cleanup deletes it.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your scripts and your saved files stay on your
computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`. If it says `still there` and names something with `nexa-air`
or `crnexaair`, that's section 7: do 7.6 now.

## 10. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, a sign-in error, or `Connection error` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` with `port=8050` in it, or `JSONDecodeError` from `mcp-local` | The booking API isn't running. Start it, as in section 2 |
| 3 | An error with code 401 or 403, or `HTTPError` with one of them | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 4 | `NotFoundError` with code 404 | Does it name a vector store? The one in `store.json` is deleted: build it again, as in section 6. If not, your mini may be only minutes old, even if it said `Succeeded`: wait five minutes, and try again |
| 5 | `azd up` says that a namespace isn't registered | Register it with `az provider register -n <namespace> --wait`, for example `Microsoft.App`. Then run `azd up` again |
| 6 | `azd up` stops at the build | Does it speak of Container Registry tasks? Then it's probably your free credits: go to 7.6. Does it miss a file in `Datasets`? Run `python generate_data.py` first |
| 7 | The agent of 7.4 says that it can't look the flight up | Ask for `/health` again, then run the command again: the app may have been asleep. If it still fails, compare the address (7.5) and the key in both files (7.3) |
| 8 | `ResourceNotFoundError` from one of the agents in 7.4 or section 8 | The name after `--connection` isn't in your project. List the connections, as in 7.3 |
| 9 | The app is in `rg-ai103-lab` after all | Don't run `azd down`. Clean up with section 9: it deletes the whole lab, the app too |
| 10 | `search-agent` stops with "A user error occurred while executing a tool call", or finds nothing | Foundry probably can't get into your search service. The roles of step 1 can take up to ten minutes to work. Did you run both? Then check the address in `search_connection.json` |
| 11 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 12 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |
| 13 | `All connection attempts failed`, or `MCPError`, from `mcp-local` | The MCP server wasn't ready in time. Try again. Still the same? Then stop the program that uses port 8051 |
| 14 | `environment already exists` from `azd env new` | You've done section 7 before. Is all of it deleted (7.6)? Then run `azd env remove nexa-air-tools`, answer with `y`, and run `azd env new` again |
| 15 | The helper in the portal answers without asking you first | It answered from its training. Start a new chat, and say in your message: look it up in Microsoft Learn |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
