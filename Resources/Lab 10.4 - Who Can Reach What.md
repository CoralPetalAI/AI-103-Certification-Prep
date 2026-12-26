<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 10.4: Who Can Reach What

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 10.4

The CISO has the export of Nexa Air's Azure estate, and an empty column for the verdict. Take one resource through the whole audit: who has a role on it,
which key opens it, and from where it can be reached. Then ask your own Foundry resource the same questions. This lab costs nothing.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Audit the search service: roles, key, network](#2-audit-the-search-service-roles-key-network) | 10.4.3, 10.4.4, 10.4.5, 10.4.7 |
| 3 | [See who reads Key Vault](#3-see-who-reads-key-vault) | 10.4.6 |
| 4 | [Read your own Foundry resource](#4-read-your-own-foundry-resource) | 10.4.2a, 10.4.5, 10.4.7 |
| 5 | [Clean up](#5-clean-up) | 1.4.8 |
| 6 | [If something goes wrong](#6-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the script of section 4 on December 21, 2026, on a Mac, on a Foundry resource of our own, and the values under "ours" come from that run. On
> December 24, we read a lab made by `lab_env.py setup` in the same way, and got the same values. We haven't tried anything here on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Two new scripts in `notebooks/`: `lesson_10_4_estate_audit.py` and `lesson_10_4_own_resource.py`. Not in your fork yet? Open your fork on GitHub, click
  **Sync fork**, then **Update branch**, and run `git pull`.
- About 45 minutes. Sections 2 and 3 only read the export, so everybody gets the same answers there.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Section 4 needs your lab in Azure. If yours is gone, set it up now, and do sections 2 and 3 in a second terminal window meanwhile, with your
environment on there, too. Setup can take 15 minutes or more when Azure is slow. You don't need a model, and an empty Foundry resource costs nothing:

```bash
az login
python labs/lab_env.py setup
```

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 10.4 - Who Can Reach What.md` in your fork.

## 2. Audit the search service: roles, key, network

Open `Datasets/documents/azure_estate.json` and find `nexa-search-prod`. Then see how much the export holds:

```bash
python notebooks/lesson_10_4_estate_audit.py load
```

**Roles.** This prints every assignment on the search service. It also prints those on the resource group and the subscription above it, because a role
reaches everything below its scope:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_10_4_estate_audit as a; [print(r['principal'].ljust(23), r['role'].ljust(30), r['level'].ljust(15), r['status']) for r in a.roles_vs_activity()['rows'] if r['scope'] == 'nexa-search-prod' or r['level'] in ('resource group', 'subscription')]"
```

| # | Who | Role, and at which level | Used in 90 days? | Keep, narrow, remove, or ask the owner? |
|---|---|---|---|---|
| 1 | ______________ | ____________________ | __________ | ____________________ |
| 2 | ______________ | ____________________ | __________ | ____________________ |
| 3 | ______________ | ____________________ | __________ | ____________________ |
| 4 | ______________ | ____________________ | __________ | ____________________ |

Which of the four can read what's in the index, and which one can change it?

My answer: ________________________________________________________________

**Key.** Six connections lead from the Foundry projects to other resources. This prints how they sign in:

```bash
python notebooks/lesson_10_4_estate_audit.py connections
```

| # | What to read | Yours |
|---|---|---|
| 1 | The connection with a key, and its project | ________________________________ |
| 2 | The service it leads to | ________________________________ |
| 3 | Does that service accept keys today? | ________________________________ |

So is the key a problem? Write down what you'd do, step by step, and in which order:

My plan: ________________________________________________________________

Then compare it with the script's plan. What did you have in another order?

```bash
python notebooks/lesson_10_4_estate_audit.py keyless
```

**Network.** This lists the AI resources that are closed to public networks, and those that aren't:

```bash
python notebooks/lesson_10_4_estate_audit.py network
```

| # | What to read | Yours |
|---|---|---|
| 1 | AI resources, and how many of them are closed | ________________ |
| 2 | The open one | ________________ |

You could close it with one switch. Who would you cut off if you did that right now? Write the steps in a safe order, and then compare them with scene
10.4.7 of the video:

My plan: ________________________________________________________________

## 3. See who reads Key Vault

Before you look: which of Nexa Air's resources would still need a secret, when nearly everything signs in with Microsoft Entra ID?

My guess: ________________________________________________________________

```bash
python notebooks/lesson_10_4_estate_audit.py key_vault
```

| # | What to read | Yours |
|---|---|---|
| 1 | Who reads the vault, and with which role | ________________________________ |
| 2 | How often in 90 days | ________________ |
| 3 | Is the vault open to public networks? | ________________ |
| 4 | Project connections that have a secret, and which one that is | ________________________________ |

Which role on this vault would be too much for that reader, and why?

My answer: ________________________________________________________________

## 4. Read your own Foundry resource

Now the same questions to your own lab. Set three variables. If you skipped setup,
`az cognitiveservices account list -g rg-ai103-lab --query "[].name" --output tsv` prints your `<name>`:

**Windows**

```powershell
$env:AZ_RG = "rg-ai103-lab"
$env:AZ_FOUNDRY = "<name>"
$env:AZ_PROJECT = "nexa-air-lab"
```

**Mac and Linux**

```bash
export AZ_RG="rg-ai103-lab"
export AZ_FOUNDRY="<name>"
export AZ_PROJECT="nexa-air-lab"
```

The script only reads. It never asks for a key or a secret, and it prints labels in place of names and email addresses:

```bash
python notebooks/lesson_10_4_own_resource.py read
```

| # | What to read | Ours | Yours |
|---|---|---|---|
| 1 | `disableLocalAuth` | true | ________________ |
| 2 | `publicNetworkAccess` | Enabled | ________________ |
| 3 | `privateEndpoints` | 0 | ________________ |
| 4 | `identity` | SystemAssigned | ________________ |
| 5 | Your own roles, and the level of each | Foundry User on the resource, from setup, and Owner on the subscription. Ours has Foundry User on the subscription, too | ________________________________ |

Your project's identity may be in the list as well, if a lab has given it a role. Your lab has no Key Vault, so that line says `none`.

### The same in the Azure portal

Only look here, and change nothing:

1. On the home page of the [Azure portal](https://portal.azure.com), click **Resource groups**, then `rg-ai103-lab`, then your Foundry resource. That's
   the line with the type **Foundry**, not **Foundry project**.
2. Click **Access control (IAM)**, then the tab **Role assignments**. Find your own two roles. Which scope does each one show?

   Foundry User: ________________________ Owner: ________________________

3. In the menu, open **Resource Management**, and click **Networking**. Which networks can reach your resource? ________________
4. Click the tab **Private endpoint connections**. How many are there? ________
5. What would stop working if you turned public access off right now? ________________________________

### Your verdict

Your resource is open to public networks, just like Nexa Air's search service. What stops a stranger who knows its address? And which of your own roles
would you give up first, if this were production?

My answer: ________________________________________________________________

## 5. Clean up

This is the last lab of Module 10, so clean up, as always. Setup brings a fresh lab back when you start Module 11. Cleanup deletes the whole group
`rg-ai103-lab` without asking, with the models, your agents, the storage account from Lab 9.1, and your Free search service if it's in there:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`. The files that your labs have saved stay on your computer. Keep the ones
that Project 3 reads: `photos.json`, `shields.json`, `run_transcripts.json`, `run_translate.json`, `forms_run.json`, `receipts_run.json`, and the folder
`.cu_cache`.

## 6. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, or a sign-in error | See rows 1 and 4 of section 8 in Lab 4.1 |
| 2 | `FileNotFoundError` with `azure_estate.json` | You're not in the root of your fork, or the data isn't there. Run `python generate_data.py` |
| 3 | `set AZ_RG, AZ_FOUNDRY, AZ_PROJECT first` | The variables live in one terminal window. Set them again in this one |
| 4 | `az cognitiveservices account show failed` | Copy the name again from the end of setup, and check that you're signed in: `az login` |
| 5 | `az cognitiveservices account project failed` | Is your project called `nexa-air-lab`? Setup gives it that name |
| 6 | `az ad signed-in-user show failed` | Your sign-in has run out, or you're signed in as an app. Run `az login` with your own account |
| 7 | An empty list under `foundry_roles` | Your account can't read role assignments. Sign in with the account that owns your subscription |
| 8 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
