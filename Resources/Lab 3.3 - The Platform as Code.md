<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 3.3: The Platform as Code

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 3.3

Compile the lesson's template, preview it, provision it with the Azure Developer CLI, and let a pipeline in your fork do the
same. The template and its two deployments cost nothing while they're idle. You pay only when the pipeline asks the agent its one
question, and that's a small fraction of a cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4 |
| 2 | [Compile the template](#2-compile-the-template) | 3.3.3 |
| 3 | [Preview it with what-if](#3-preview-it-with-what-if) | 3.3.4 |
| 4 | [Provision it with azd](#4-provision-it-with-azd) | 3.3.5 |
| 5 | [Set up the pipeline](#5-set-up-the-pipeline) | 3.3.6 |
| 6 | [Push a change](#6-push-a-change) | 3.3.6, 3.3.8 |
| 7 | [Add the agent](#7-add-the-agent) | 3.3.7, 3.3.8 |
| 8 | [Clean up](#8-clean-up) | 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran this lab on December 23 and 24, 2026, on a Mac: sections 2 to 7 with both jobs of the pipeline to their end, and the
> cleanup of section 8. We left out the image model, because we had no quota for it. We used a new repository instead of a fork, and
> worked from the command line. So we haven't seen **Sync fork**, or any of GitHub's pages, and the steps in the Azure portal and the
> Foundry portal weren't part of that run. We haven't tried Windows or Linux either.
> Your screen may differ from the words here. If a step stops, look in section 9 first, then ask the Petal Agent or your instructor.

## 1. Before you start

- Your fork from Lesson 1.4, the Azure CLI and the Azure Developer CLI. You don't need the Nexa Air data.
- These four files. If they aren't in your fork yet, open your fork on GitHub, click **Sync fork**, then **Update branch**, and run
  `git pull`.

  | # | File | What it is |
  |---|---|---|
  | 1 | `infra/main.bicep` | The template: the Foundry resource, its project, two deployments and a role |
  | 2 | `infra/main.parameters.json` | Fills in the template's values from your azd environment |
  | 3 | `azure.yaml` | Names the azd project and points to `infra` |
  | 4 | `.github/workflows/foundry-cicd.yml` | The pipeline |

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Then set up your lab in Azure. If it's still there from Lab 3.2, skip this step. Setup can take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. You need both below. If you skipped setup,
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints the name, and your endpoint is
`https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`.

Every command in this lab is one line. If you're reading the PDF, copy the commands from
`Resources/Lab 3.3 - The Platform as Code.md` in your fork.

## 2. Compile the template

This runs on your computer. The first time, the Azure CLI installs Bicep before it starts:

```bash
az bicep build --file infra/main.bicep
```

The first run may print a warning about `bicep.use_binary_from_path`. Ignore it. Otherwise, no output means no mistakes. The command
also writes the compiled template to `infra/main.json`. You don't need that file, and Git ignores it.

Open `infra/main.bicep` in VS Code and find the settings you wrote down in Lab 3.2. Each row of `deployments` holds a name, a model,
its version, the type and the capacity. The mini's capacity is 10, your lab's size: the 47 units in your table are for production.
The loop under `modelDeployments` adds the upgrade option and the guardrail.

## 3. Preview it with what-if

The second row of `deployments` is an image model, and it needs two free units of quota. Check yours first. This only reads:

```bash
az cognitiveservices usage list --location eastus2 --query "[?contains(name.value, 'gpt-image-2.6-flare')].{name:name.value, used:currentValue, limit:limit}" --output table
```

If `Limit` minus `Used` is less than 2, or if there's no row at all, delete the line that starts with
`{ name: 'gpt-image-2.6-flare'` from `infra/main.bicep` and save the file. Without the quota, Azure refuses the whole template.
The rest of the lab works without this model.

Now preview the template against your lab group. What-if changes nothing, and it's free:

```bash
az deployment group what-if -g rg-ai103-lab --template-file infra/main.bicep --parameters foundryName=<name>
```

Read each line that starts with a sign:

| # | Sign | What you should find | Is it real? |
|---|---|---|---|
| 1 | `+`&nbsp;Create | The deployments your lab doesn't have yet | Yes |
| 2 | `~`&nbsp;Modify | Your Foundry resource, with values such as `properties.associatedProjects` and `properties.defaultProject` | No, that's noise: the service fills these in |
| 3 | `~`&nbsp;Modify | The same resource, with a line `- tags:` and your two tags under it | Yes: this command passes no tags, so the template would take yours away. In section 4, azd passes `program` again and adds a tag of its own. Only `purpose` goes, and nothing needs it |
| 4 | `~`&nbsp;Modify | Your project `nexa-air-lab`, or a deployment that's still there from Lab 3.2 | Read each property. The ones the service fills in are noise |

Under a `~` line, each value has its own sign. A `-` (Delete) there only marks a value that the template doesn't name. Apart from the
tags, nothing in your lab is deleted.

Now look for drift. Setup gave you the **Foundry User** role by hand, in Lesson 1.4. Preview the template again, and this time
let it give you the same role:

```bash
az deployment group what-if -g rg-ai103-lab --template-file infra/main.bicep --parameters foundryName=<name> developerPrincipalId=$(az ad signed-in-user show --query id --output tsv)
```

There's one more `+` line, a role assignment. You already have that role, so a real deployment would stop with
`RoleAssignmentExists`. That's why you leave this value empty in the next section.

## 4. Provision it with azd

Let the Azure Developer CLI use the sign-in you already have:

```bash
azd config set auth.useAzCliAuth true
```

This prints your subscription's ID:

```bash
az account show --query id --output tsv
```

Create an azd environment for your lab, and fill in the values the parameters file asks for:

```bash
azd env new ai103-lab --subscription <subscription-id> --location eastus2
azd env set AZURE_RESOURCE_GROUP=rg-ai103-lab
azd env set AZURE_FOUNDRY_NAME=<name>
azd env set AZURE_DEVELOPER_PRINCIPAL_ID=
```

The last one stays empty on purpose. Check all of them with `azd env get-values`. They're stored in the folder `.azure`, which
stays out of Git.

Preview once more, this time with azd. It takes a minute or two, and lists each resource with the change planned for it:

```bash
azd provision --preview
```

Then provision. It takes a few minutes, and costs nothing until something uses the deployments:

```bash
azd provision
```

Check what's there now:

```bash
az cognitiveservices account deployment list --query "[].{name:name, sku:sku.name, units:sku.capacity}" --output table -g rg-ai103-lab -n <name>
```

You should see `gpt-5.4-mini` with 10 units, and the image model with 2 if you kept its line.

### Look it up in the Azure portal

azd printed what it did, and Azure kept a record of it, too:

1. Open [portal.azure.com](https://portal.azure.com) and sign in with the same account. On its home page, click **Resource groups**,
   then `rg-ai103-lab`.
2. At the top of the page, open **Essentials**, and find the word **Deployments**. Beside it, you see how many succeeded. Click that.
3. Open the newest one. Is every resource of your template there, and what does its status say?
4. At the left, click **Template**. Do you recognize your file? It's the same template as JSON, like the one in `infra/main.json`.

## 5. Set up the pipeline

### 5.1 Turn on Actions

Open your fork on GitHub and click **Actions**. If workflows are off, turn them on with the button there. This lab's workflow is
**Foundry platform CI/CD**. The other one, **Validate data**, runs on every push to `main`. It never touches Azure, so you can ignore
it here. GitHub runs both for free in a public fork. In a private copy, they use up your free minutes for the month.

### 5.2 Let azd make the identity

Check your version with `azd version`. You need 1.37.0 or newer: older versions can't make the agent in section 7, and the oldest
don't know the sign-in format that GitHub gives new forks. If yours is older, update azd the way you installed it.

This command creates a managed identity for the pipeline, two federated credentials for your fork, one for `main` and one for pull
requests, and the variables on GitHub. It costs nothing. Microsoft still labels it Beta:

```bash
azd pipeline config --provider github --principal-role Contributor
```

Without `--principal-role`, the identity could also hand out roles, and this pipeline doesn't need that. Contributor covers your
whole subscription, not only the lab. With it, a workflow in your fork can create, change and delete almost anything there, and that
can cost money. The command offers nothing narrower. So use a subscription without anything important in it, let nobody else push to
your fork, and remove the identity in section 8.

azd 1.41.0 asks these questions, in this order. Another version may word them differently. Questions 3 and 10 suggest Yes, so type
`n` there, then press Enter:

| # | Question | Your answer |
|---|---|---|
| 1 | "Log in using the GitHub CLI?" Only if you aren't signed in | Yes, with the account that owns your fork |
| 2 | "Select how to authenticate the pipeline to Azure" | **Federated Managed Identity (MSI + OIDC)**, the recommended one. It needs no app registration |
| 3 | "Add the default azure-dev.yml file?" | **No.** Your fork has the lesson's workflow |
| 4 | "Create a new User Managed Identity (MSI) or use an existing one?" | Create new |
| 5 | "Select the location to create the MSI" | East US 2 |
| 6 | "Pick a resource group to use" | **Create a new resource group.** Never `rg-ai103-lab`, because lab cleanup deletes that one |
| 7 | "Enter a name for the new resource group" | Press Enter to take `rg-nexa-air-foundry-msi` |
| 8 | "Select how to configure federated identity credential subjects" | Use detected subjects |
| 9 | "The variable AZURE_ENV_NAME exists in the pipeline but is no longer required. What would you like azd to do?" | Ignore and keep the variable |
| 10 | "Commit and push your local changes to start the pipeline?" | **No**, not yet |

### 5.3 Check the variables

On GitHub, open your fork's **Settings**, then **Secrets and variables**, then **Actions**, and the tab **Variables**. azd has set
the six that the workflow needs, and `AZURE_ENV_NAME`. Leave that one there: the workflow doesn't use it. If one of the six is missing,
add it:

| # | Variable | Value |
|---|---|---|
| 1 | `AZURE_CLIENT_ID` | The client ID of the new identity. You need it again in sections 7 and 8. `az identity show -g rg-nexa-air-foundry-msi -n msi-nexa-air-foundry --query clientId --output tsv` prints it |
| 2 | `AZURE_TENANT_ID` | `az account show --query tenantId --output tsv` prints it |
| 3 | `AZURE_SUBSCRIPTION_ID` | The ID from section 4 |
| 4 | `AZURE_LOCATION` | `eastus2` |
| 5 | `AZURE_RESOURCE_GROUP` | `rg-ai103-lab` |
| 6 | `AZURE_FOUNDRY_NAME` | Your `<name>` |

They're names and IDs, not passwords. But GitHub doesn't hide variables in the run logs, and in a public fork others may read them
there. So never put a key in a variable.

## 6. Push a change

**When does the workflow run?** Not on every push. A push to `main` starts it only if it changes a file that its `paths:` line names:
`azure.yaml`, the workflow file itself, something in `infra` or `nexa-triage`, or the policy app of Lesson 4.3,
`notebooks/lesson_4_3_rag_app.py`. Push any other notebook, and only **Validate data** runs. To start it without a change, open **Actions**, then **Foundry platform CI/CD**, and click **Run workflow**.

1. In `infra/main.bicep`, change the mini's `capacity: 10` to `capacity: 12`, and save the file.
2. Commit the change and push it:

   ```bash
   git add infra/main.bicep
   git commit -m "Raise the mini to 12 units"
   git push
   ```

3. Open **Actions** on GitHub, click **Foundry platform CI/CD** on the left, then the run with your commit's message, then the job
   `platform`. Read the step **Preview the changes** first. It lists each resource with its planned change. Look for the mini's
   deployment: its capacity goes from 10 to 12. The rest is what you saw in section 3, noise and tags. The next step makes the changes.
4. The job can be done in two minutes, or take more than ten. When it's done, run the last command of section 4 again. The mini has
   12 units now, and nobody touched the portal.

The second job, `agent`, says that it was skipped. It waits for section 7. The third, `evaluate`, is skipped too. It belongs to Lesson
4.5, and it stays off, and costs nothing, until you switch it on in Lab 4.5.

## 7. Add the agent

The triage agent is a prompt agent: a model with instructions, and no code of its own. The `azd` commands for prompt agents are still
in preview, so Microsoft may change them. We used azd 1.41.0. If a command here doesn't work any more, look at
[Microsoft's quickstart for this pipeline](https://learn.microsoft.com/azure/foundry/agents/quickstarts/set-up-cicd-prompt-agent).

1. Install azd's Foundry extension:

   ```bash
   azd extension install microsoft.foundry
   ```

2. This prints your project's resource ID. You need it in steps 3 and 7:

   ```bash
   az cognitiveservices account project show -g rg-ai103-lab -n <name> --project-name nexa-air-lab --query id --output tsv
   ```

3. Create the agent's project file. The agent gets an azd project of its own, so don't do it in your fork. In the root of
   your fork, azd changes the platform's `azure.yaml` and then stops with an error, and in a folder inside it, azd stops at once. Go to
   the folder above your fork, and run it there:

   ```bash
   cd ..
   azd ai agent init --no-prompt --kind prompt --agent-name nexa-triage --model-deployment gpt-5.4-mini --project-id "<project ID>"
   ```

   `--model-deployment` takes the name of a deployment you already have. `--model` would add a new one. azd makes a folder
   `nexa-triage`, next to your fork.
4. Go back into your fork, and copy that one file. Leave the rest: it holds azd's settings and a Git repository of its own.

   ```bash
   cd AI-103-Certification-Prep
   mkdir nexa-triage
   cp ../nexa-triage/azure.yaml nexa-triage/azure.yaml
   ```

5. Open `nexa-triage/azure.yaml` in VS Code. `model:` should say `gpt-5.4-mini`. After `instructions:` there's a placeholder, "You are a
   helpful AI assistant. Replace these instructions before deploying." Replace it with the triage agent's instructions from Lab 3.2.
   Keep `instructions:` where it stands, and indent the lines under it a little more:

   ```yaml
   instructions: |
     You triage messages from Nexa Air travelers. Reply only with JSON:
     {"flight_number": "<the Nexa Air flight number, or null>",
     "language": "<ISO 639-1 code>"}.
     A booking reference is not a flight number.
   ```

6. Give the pipeline's identity the **Foundry User** role on your Foundry resource, so that it may create agents. The long code is
   the role's ID, the same as in the template:

   ```bash
   az role assignment create --assignee <AZURE_CLIENT_ID> --role 53ca6127-db72-4b80-b1b0-d745d6d5456d --scope $(az cognitiveservices account show -g rg-ai103-lab -n <name> --query id --output tsv)
   ```

7. Add two more variables, in the same place as in section 5.3. The second job starts only when the first of them exists:

   | # | Variable | Value |
   |---|---|---|
   | 1 | `AZURE_AI_PROJECT_ID` | The resource ID from step 2 |
   | 2 | `FOUNDRY_PROJECT_ENDPOINT` | The `projectEndpoint` from setup |

8. Push the agent. Its one question to the mini costs a small fraction of a cent:

   ```bash
   git add nexa-triage
   git commit -m "Add the triage agent"
   git push
   ```

The first job runs again, and then the second. Its last step, **Check it answers**, passes when the agent gives an answer. Then change
one sentence of the instructions and push again: the pipeline deploys a new version.

Look at the result in the [Foundry portal](https://ai.azure.com). On your project's home page, click **Agents**, in the menu, then
`nexa-triage`. At the top, open the list beside **Version**. After your second push, there are two. Is the agent of Lab 3.2 still there?
Then its versions stand in the list, too: the two newest are your pipeline's.

In both runs, look at the provision step of the first job too. It says `Skipped: Didn't find new changes.` That's not an error. azd
compares your template with its own last deployment, not with what's in Azure now, and you haven't touched `infra`. So a change by hand,
like the busy day's fix in the lesson, stays for now: the preview shows it, but azd doesn't undo it. The next change to the template
puts back the code's value.

### Optional: change it by hand

See it for yourself. Your template says 12 units since section 6, so give the mini 11 by hand. Do it only once: after three changes in
ten minutes, Azure's fraud protection stopped ours (section 9, row 4).

1. In the Foundry portal, on the home page, click **Manage**, at the top, then **Quota**.
2. Open the line of `gpt-5.4-mini`. In its details, at the right, click **Edit**. Under **New quota allocation**, type `11`, because the field
   counts in thousands of tokens a minute, and save.
3. Change one more sentence of the agent's instructions, and push it, as before.
4. On GitHub, open the new run, then the job `platform`. In the step **Preview the changes**, do you see the difference? Now read the
   step after it. Did it put the number back?

We did this on December 24, 2026, with a command in place of the portal. The preview said `11 => 12`. Then azd said
`Skipped: Didn't find new changes.`, and the mini stayed at 11.

## 8. Clean up

Cleanup deletes the whole group `rg-ai103-lab` without asking: the Foundry resource, the deployments and the agent.

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

> [!WARNING]
> Don't clean up with `azd down`. It deletes the whole group too, but it purges the Foundry resource only with `--purge`, or if you
> say yes when it asks. The lab script always purges it, so the name is free for your next lab.

The pipeline's identity is in its own group, `rg-nexa-air-foundry-msi`. The lab script doesn't touch or count that one, so the
identity stays. It costs nothing. Decide now:

- **You're going on to the first project:** keep the identity and the variables, because its pipeline signs in the same way. Don't
  push anything that starts the workflow (section 6) while your lab is cleaned up. **Sync fork** may start it too, when it brings a new
  version of one of those files. If your lab is cleaned up, or you don't want a run, delete the variable `AZURE_CLIENT_ID` before you
  sync, and add it again when you need the pipeline (section 5.3). The **Foundry User** role went with the Foundry resource: after your next
  setup, give it to the identity again, as in section 7. After that project, come back and remove the identity.
- **You're done with pipelines for now:** remove the identity in three steps.

  1. Its Contributor role first. The role sits on your subscription, not in the group, so deleting the group wouldn't remove it.
     Look it up. This only reads:

     ```bash
     az role assignment list --assignee <AZURE_CLIENT_ID> --role Contributor --scope /subscriptions/<subscription-id> --query "[].[principalName, roleDefinitionName, id]" --output tsv
     ```

     You should see one line: your `AZURE_CLIENT_ID`, `Contributor`, and a long ID that starts with `/subscriptions/`. If you see
     anything else, stop, and delete nothing. If it's right, delete this one role by its long ID:

     ```bash
     az role assignment delete --ids "<the long ID>"
     ```

     Always use the ID. With only a scope, this command would delete everyone's roles on your subscription, yours too.

  2. Then its group. The first command should list one resource, the identity `msi-nexa-air-foundry`. The second makes azd forget
     the identity. The third asks for a `y`, then deletes the group, and with it the identity and its federated credentials. If the
     list shows more than the identity, answer `n`, and delete only the identity, in the Azure portal:

     ```bash
     az resource list -g rg-nexa-air-foundry-msi --output table
     azd env set AZURE_PIPELINE_MSI_CLIENT_ID=
     az group delete --name rg-nexa-air-foundry-msi
     ```

  3. On GitHub, delete the variable `AZURE_CLIENT_ID`. Without it, the workflow skips all its jobs.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `InsufficientQuota` | The message names the model. For the image model, see section 3. For the mini, use a smaller `capacity` |
| 2 | `RoleAssignmentExists` | Run `azd env set AZURE_DEVELOPER_PRINCIPAL_ID=` with nothing after the sign, then provision again. Just trying again doesn't help |
| 3 | `RequestConflict`, "Another operation is in progress" | Wait a minute, then provision again |
| 4 | `715-123420`, "unusual activity" | Azure's automatic fraud protection stopped the deployment, on your computer or in the pipeline. Your files aren't the reason, even if azd says that the template contains errors. What you had before is still there. First, wait some hours, or a day: half an hour wasn't enough for us. Then run `azd provision` again, or click **Re-run failed jobs**. Don't delete and create things again: that can make it look worse. If it stays, open a support request in the Azure portal |
| 5 | `environment already exists` | You've done this lab before. Run `azd env select ai103-lab`, then the `azd env set` lines |
| 6 | `azd` isn't found | Follow section 2.4 of the Setup Guide, then open a new terminal |
| 7 | `requires interactive input` from `azd pipeline config` | Run it in a normal terminal window, not from a script or an AI assistant |
| 8 | You pushed, but **Foundry platform CI/CD** has no run | Actions is still off, or your push changed none of the files in section 6 |
| 9 | All three jobs are skipped | `AZURE_CLIENT_ID` is missing from the tab **Variables**. See section 5.3 |
| 10 | The sign-in step fails, for example with `AADSTS700213` | The identity's federated credentials don't match your fork. Check `azd version` (section 5.2), then run `azd pipeline config` again. It keeps the same identity |
| 11 | `cannot initialize in a subdirectory` | You're in a folder inside your fork. Run the command in the folder above your fork (section 7, step 3) |
| 12 | `incompatible infrastructure provider "bicep"` | You're in the root of your fork, and azd has changed the platform's `azure.yaml`. Run `git restore azure.yaml`, then run the command in the folder above (section 7, step 3). In step 4, `mkdir` will say that `nexa-triage` exists: azd left that folder there, empty. Go on with the next line |
| 13 | The second job can't find `nexa-triage` | The folder must be in the root of your fork, with `azure.yaml` in it, and pushed |
| 14 | The second job stops with an error about permission or access | The role from section 7 isn't active yet. Wait up to ten minutes, then click **Re-run failed jobs** |
| 15 | `Author identity unknown` when you commit | Run the two `git config` commands that Git prints, with your own name and email address, then commit again |
| 16 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
