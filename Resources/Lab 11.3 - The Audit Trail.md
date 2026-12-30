<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 11.3: The Audit Trail

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 11.3

Match every action of the pilot to its approval, and add the policy's limits to the daily job. Then trace one refund that can stand as a record, read
how long your workspace keeps it, and verify your pictures from Lab 7.1. This lab costs about one cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 6.3, 7.1 |
| 2 | [Audit the approvals](#2-audit-the-approvals) | 11.3.5 |
| 3 | [Add the limits to the daily job](#3-add-the-limits-to-the-daily-job) | 11.3.6 |
| 4 | [Trace one refund](#4-trace-one-refund) | 11.3.3 |
| 5 | [How long will it last?](#5-how-long-will-it-last) | 11.3.4 |
| 6 | [Verify your pictures](#6-verify-your-pictures) | 11.3.7 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran section 4 and the commands of section 6 on December 22, 2026, on a Mac, in a project of our own, with a storage account that we had already. The
> results under "ours" come from those runs. On December 26, we ran the commands of sections 4 to 6 as they stand here, and made the
> storage account with them. We sent the query of section 4 from the command line, not in the portal, and we haven't done the portal steps of
> section 5 yet. We tried nothing on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Three scripts in `notebooks/` that start with `lesson_11_3_`, and `lesson_6_3_trace_app.py` from Lab 6.3, which one of them loads. Not in your fork
  yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`. You don't need a result of Lab 6.3.
- **For section 6, files of Lab 7.1:** `quality.json` and `reference.json` in the root of your fork, and four pictures in `notebooks/out/`. Are they gone?
  The commands `quality` and `reference` of Lab 7.1 make them again, for about 12 cents. You need section 1 of that lab first.

Sections 2 and 3 need no Azure. You can do them first, or alone.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

**What it costs.** These are the prices for East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 24, 2026:

| # | What you pay for | US dollars | This lab |
|---|---|---|---|
| 1 | The mini, in and out: one call for each refund that you trace | 0.825 and 4.95 for a million tokens | Less than a cent |
| 2 | Application Insights and its workspace | The first 5 GB a month are free, then 2.76 for each GB | Nothing: a few spans |
| 3 | A storage account with five pictures in it, in section 6 | About 2 cents a month for a whole GB | Far less than a cent |
| 4 | Content provenance detection, in preview | Free, says Microsoft's page of December 6, 2026 | Nothing |

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 11.3 - The Audit Trail.md` in your fork.

## 2. Audit the approvals

You have two records of May 2027. `Datasets/approvals.csv` holds each rebooking, refund and voucher that the pilot proposed, and who decided.
`Datasets/pilot_calls.csv` holds every call, with the tool and the HTTP status. How many of about 2,900 actions ran without an approval?

My guess: ______

```bash
python notebooks/lesson_11_3_approval_audit.py --save approval_audit.json
```

It matches every action that ran to an approved record for the same conversation and the same action. The file is in `notebooks/`, next to the script. Your
numbers must be the same as in the lesson, because the data is the same:

| # | What to look up | Yours |
|---|---|---|
| 1 | Actions that ran | ________________ |
| 2 | Matched to an approved record | ________________ |
| 3 | Not matched, and which tool it was | ________________ |
| 4 | Their day and hours, in Central time: `by_hour` in the file | ________________ |
| 5 | Approval requests that were throttled in May: count `throttled_requests` | ________________ |

Now follow one of the actions without an approval, call by call. Open `notebooks/approval_audit.json`, and look for the first entry of `paths`. What
happened to its approval request, and what did the agent do next?

My answer: ________________________________________________________________

Your colleague wants to save time, and only count the throttled requests. Why is that number wrong?

My answer: ________________________________________________________________

## 3. Add the limits to the daily job

An approval isn't enough. It has to come from somebody who may give it. Open the page
`Datasets/documents/policy/compensation-goodwill-policy.html` in your browser, and go to "How decisions are approved". Who may approve a refund of $1,200?

My answer: ________________________________________________________________

The script knows these limits, too: see `limits` and `daily_check`. So far, the daily job only looks for actions without a record. Run it again
over May, with the limits in it:

```bash
python notebooks/lesson_11_3_approval_audit.py --with-limits
```

| # | What to look up | Yours |
|---|---|---|
| 1 | Decisions above the approver's limit | ________________ |
| 2 | Approved and paid, of these | ________________ |
| 3 | Their sum in US dollars | ________________ |
| 4 | Days with an alert, before and after you added the limits | ________________ |

One of the decisions above the limit raises no alert. Which one, and is that right?

My answer: ________________________________________________________________

## 4. Trace one refund

One refund, end to end: the agent asks for a quote and an approval, a supervisor decides, and the refund runs. Start on your computer. This needs
no Azure, and shows you the parts:

```bash
python notebooks/lesson_11_3_audit_trace.py local --save audit_local.json
```

Open `notebooks/audit_local.json`. `api_audit` is what the booking API wrote down, and `spans_sent` is what the agent's code put on its spans. Find the
answers in the span `execute_tool create_refund`:

| # | An auditor's question | The attribute's name | Yours |
|---|---|---|---|
| 1 | Who acted? | ________________________ | ________________ |
| 2 | For which booking? | ________________________ | ________________ |
| 3 | Under which approval? | ________________________ | ________________ |
| 4 | Who approved it? | ________________________ | ________________ |
| 5 | What did the API answer? | ________________________ | ________________ |

Now the same into your own Application Insights. Set up your lab in Azure. If an earlier lab and its mini are still there, go to the endpoint variable.
Setup can take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and a new role can take up to ten minutes to
work. Deploy the mini:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --model-name gpt-5.4-mini --model-version 2026-03-17 --model-format OpenAI --sku-name DataZoneStandard --sku-capacity 50
```

Look for `"provisioningState": "Succeeded"` in the answer. If it says `Creating`, ask again after a minute:
`az cognitiveservices account deployment show --deployment-name gpt-5.4-mini -g rg-ai103-lab -n <name> --query properties.provisioningState --output tsv`.

Set the endpoint variable in this terminal window, with the `projectEndpoint` from setup. If you skipped setup,
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your `<name>`, and your endpoint is
`https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
```

**Application Insights.** Your spans need a place to go. Do section 3 of Lab 4.6: its three commands create a workspace and Application
Insights, and connect them to your project. Have you cleaned up since you did that? Then do it again, because cleanup deleted all three. Then
set its ID in the same window, so that the script can read your spans back:

**Windows**

```powershell
$env:APPINSIGHTS_RESOURCE_ID = az monitor app-insights component show -g rg-ai103-lab -a <name>-insights --query id --output tsv
```

**Mac and Linux**

```bash
export APPINSIGHTS_RESOURCE_ID=$(az monitor app-insights component show -g rg-ai103-lab -a <name>-insights --query id --output tsv)
```

Check it. This must print a long line that starts with `/subscriptions/`:

```bash
python -c "import os; print(os.environ['APPINSIGHTS_RESOURCE_ID'])"
```

Trace the refund. The mini writes the sentence that the supervisor reads:

```bash
python notebooks/lesson_11_3_audit_trace.py run --save audit_run.json
```

The spans take two to five minutes to arrive, and the script waits for them, up to 15 minutes. Then find the approval ID in both records:

```bash
python -c "import json; d = json.load(open('notebooks/audit_run.json', encoding='utf-8')); i = d['approval']['approval_id']; print(i, 'in the API log:', *[(x['method'], x['path'], x['status'], x['caller']) for x in d['api_audit'] if x['approval_id'] == i], 'in the trace:', *[(r['name'], r['customDimensions'].get('nexa.api.status')) for r in d.get('readback', []) if r['customDimensions'].get('nexa.approval_id') == i], sep='\n')"
```

Ours stood on three lines of the API's log and on two spans. Is there nothing under `in the trace`? Then your spans weren't there in time. This asks
again, for free. Put the long command after it once more:

```bash
python notebooks/lesson_11_3_audit_trace.py readback --save audit_run.json
```

Still nothing after ten minutes, and you created your Application Insights only today? Then the first spans may be lost, as in Lab 6.3, section 3. Do
`run` again.

### Start from the approval, in the Azure portal

An auditor starts from the approval, not from your file:

1. On the home page of the [Azure portal](https://portal.azure.com), click the search box, type `<name>-insights`, and open it.
2. In its menu, find the group **Monitoring**, open it if it's closed, and click **Logs**.
3. If a window with example queries comes up, close it. If the editor shows **Simple mode**, change it to **KQL mode**.
4. Paste this query:

   ```kusto
   dependencies
   | where timestamp > ago(1d)
   | where tostring(customDimensions["nexa.approval_id"]) == "<approval ID>"
   | project timestamp, name, customDimensions["nexa.api.status"], customDimensions["nexa.approval.approver_role"]
   ```

5. It still has a gap. Put your approval ID in the place of `<approval ID>`, between the quotes. The script printed it at the end of its run, under
   `approval`. With the gap left in, you get no rows.
6. Click **Run**.

You should see the same two spans. On which of them is the approver's role still empty, and why?

My answer: ________________________________________________________________

## 5. How long will it last?

A record only helps if it's still there. These two commands replace the video's bash script, and only read: first the workspace's own setting,
then the four tables where your spans can land:

```bash
az monitor log-analytics workspace show -g rg-ai103-lab -n <name>-logs --query "{workspace:name, days:retentionInDays}" --output table
```

```bash
az monitor log-analytics workspace table list -g rg-ai103-lab --workspace-name <name>-logs --query "[?contains('AppDependencies AppRequests AppTraces AppExceptions', name)].{table:name, plan:plan, days:retentionInDays, total:totalRetentionInDays}" --output table
```

| # | Table | Days and total, ours | Yours |
|---|---|---|---|
| 1 | `AppDependencies` | 90 and 90 | ________________ |
| 2 | `AppExceptions` | 90 and 90 | ________________ |
| 3 | `AppRequests` | 90 and 90 | ________________ |
| 4 | `AppTraces` | 90 and 90 | ________________ |

### The same in the Azure portal

1. On the portal's home page, search for `<name>-logs`, and open it.
2. In its menu, click **Tables**. It should be in the group **Settings**, which may be closed. The list is long, so type `AppDependencies` into the
   box that filters it. Do you see the same two times? ________
3. Click the three dots at the end of its row, then **Manage table**.
4. Look at the total retention. Which entry would keep your spans for seven years? ________________
5. Click **Cancel**, so that nothing changes. If you picked another time first, the browser asks whether your unsaved edits may go: click **OK**.

This is the command that would keep your action spans for seven years. **Don't run it here:** the long-term storage is billed, and you delete your lab today anyway.

```text
az monitor log-analytics workspace table update -g rg-ai103-lab --workspace-name <name>-logs -n AppDependencies --retention-time 90 --total-retention-time 2556
```

Would you keep the other three tables for seven years, too?

My answer: ________________________________________________________________

### Azure's own records

1. On the portal's home page, search for your `<name>`, and open your Foundry resource.
2. In its menu, click **Activity log**. Find the deployment of your mini: who made it, and when? If the list is empty, choose a longer time.

   My answer: ________________________________________________________________

3. In the same menu, find the group **Monitoring**, open it if it's closed, and click **Diagnostic settings**, then **Add diagnostic setting**.
4. Read under **Logs** what it could collect, and under **Destination details** where it could send that. Then close the form without saving,
   because you pay for what the workspace collects.

## 6. Verify your pictures

First read what the four pictures say about themselves. This needs no Azure. It also makes a fifth file, a copy of the medium one without its
metadata, as many apps and websites save a picture:

```bash
python notebooks/lesson_11_3_provenance.py read --save provenance.json
```

Open `notebooks/out/gate-dawn-medium-stripped.jpg` next to its original. Can you see a difference?

My answer: ________________________________________________________________

Reading isn't verifying. The detection API reads the files from a storage account, so they have to go there. Do you still have the storage account of Lab 9.1?
Then take it, and skip this command. If not, choose a name with 3 to 24 small letters and digits that nobody else has:

```bash
az storage account create -g rg-ai103-lab -n <your-storage> -l eastus2 --sku Standard_LRS --kind StorageV2 --min-tls-version TLS1_2 --allow-blob-public-access false --allow-shared-key-access false --tags program=AI-103 purpose=lab
```

You need a role to write into it. It can take up to ten minutes to work:

```bash
az role assignment create --assignee $(az ad signed-in-user show --query id --output tsv) --role "Storage Blob Data Contributor" --scope $(az storage account show -g rg-ai103-lab -n <your-storage> --query id --output tsv)
```

Make the container, and upload the five pictures:

```bash
az storage container create --account-name <your-storage> -n provenance --auth-mode login
az storage blob upload-batch --account-name <your-storage> -d provenance -s notebooks/out --pattern "gate-d*.jpg" --auth-mode login --overwrite
```

The API doesn't read them as you, but with the identity of your Foundry resource. Give that identity the right to read, and only in this container:

```bash
az role assignment create --assignee-object-id $(az cognitiveservices account show -g rg-ai103-lab -n <name> --query identity.principalId --output tsv) --assignee-principal-type ServicePrincipal --role "Storage Blob Data Reader" --scope "$(az storage account show -g rg-ai103-lab -n <your-storage> --query id --output tsv)/blobServices/default/containers/provenance"
```

Wait up to ten minutes for this role, too. What will the API say about the stripped copy?

My guess: ________________________________________________________________

```bash
python notebooks/lesson_11_3_provenance.py detect --endpoint https://<name>.cognitiveservices.azure.com --account <your-storage> --save provenance_detect.json
```

| # | The picture | Found, ours | Yours |
|---|---|---|---|
| 1 | `gate-dawn-low.jpg` | Watermark, C2PA | ________________ |
| 2 | `gate-dawn-medium.jpg` | Watermark, C2PA | ________________ |
| 3 | `gate-dawn-high.jpg` | Watermark, C2PA | ________________ |
| 4 | `gate-dusk-from-ref04.jpg` | Watermark, C2PA | ________________ |
| 5 | `gate-dawn-medium-stripped.jpg` | Watermark | ________________ |

Suppose the API finds nothing in some other picture. What do you know then about who made it?

My answer: ________________________________________________________________

Look at `record` in `notebooks/provenance.json`: that's your own record for each picture. Which field is empty in all five, and how would you fill it next time?

My answer: ________________________________________________________________

## 7. Clean up

Are you doing Lab 11.4 today? Its last section uses the lab and the mini, so keep them, and clean up there. Otherwise clean up now. Cleanup deletes the
whole group `rg-ai103-lab` without asking, with the workspace, your traces, the storage account and its roles. Your files stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, or `NotFoundError` with code 404 | See rows 1 to 6 of section 8 in Lab 4.1 |
| 2 | `ResourceNotFoundError: No Application Insights connection found` | Your project has no Application Insights connection yet. See section 3 of Lab 4.6 |
| 3 | `KeyError: 'APPINSIGHTS_RESOURCE_ID'`, or the check prints an empty line | The variable isn't set in this window, or your `<name>` is wrong. Set it again, and do `run` again |
| 4 | `script isn't beside this one` | `notebooks/lesson_6_3_trace_app.py` is missing. Never had it? Sync your fork, as in section 1. Renamed or deleted it? Run `git restore` with this path |
| 5 | `quality.json not found`, or the name of a picture | The files of Lab 7.1 aren't there. See section 1 |
| 6 | `You do not have the required permissions`, or `AuthorizationPermissionMismatch`, from `az storage` | Your storage role isn't active yet. Wait up to ten minutes |
| 7 | `StorageAccountAlreadyTaken` | Somebody else has this name. Choose another one |
| 8 | `detect` prints an error about access to the file | The role of your Foundry resource isn't active yet. Wait up to ten minutes, and run `detect` again. It's free |
| 9 | `PermissionDenied`, 401 or 403, from `run` or `detect` | Your Foundry User role isn't working yet. Wait up to ten minutes |
| 10 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2. Does it say `715-123420`, "unusual activity"? Then Azure's automatic fraud protection stopped it. Wait some hours, or a day, and run the same command again. Don't delete and create things again: that can make it look worse. See row 4 of section 9 in Lab 3.3 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
