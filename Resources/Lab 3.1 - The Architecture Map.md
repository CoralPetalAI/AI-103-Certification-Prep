<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 3.1: The Architecture Map

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 3.1

Run the lesson's script, read what your own regions offer, add a test environment to the design, and draw it. This lab
only reads from Azure, so there's nothing to pay for or clean up.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Run the architecture map](#2-run-the-architecture-map) | 3.1.4, 3.1.8 |
| 3 | [Check your regions and your quota](#3-check-your-regions-and-your-quota) | 3.1.4 |
| 4 | [Add the test environment](#4-add-the-test-environment) | 3.1.4a |
| 5 | [Draw the diagram](#5-draw-the-diagram) | 3.1.8 |
| 6 | [If something goes wrong](#6-if-something-goes-wrong) | Any time |

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_3_1_architecture_map.py`. If it isn't in your fork yet, open your fork on GitHub, click **Sync fork**,
  then **Update branch**, and run `git pull`.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

## 2. Run the architecture map

The script reads the eight requirements from `Datasets/documents/engagement/architecture-requirements.md`, and prints the
parts of our design that answer each one:

```bash
python notebooks/lesson_3_1_architecture_map.py --zones
```

The last three lines should be the lesson's:

```text
8 requirements, 11 design parts; 4 projects in each Foundry resource
Data zone US:  3,502,899 chat and app contacts in 2026  (88.0%)
Data zone EU:    478,682 chat and app contacts in 2026  (12.0%)
```

## 3. Check your regions and your quota

This lab doesn't need setup, only a sign-in. Ask Azure which deployment types each region offers for gpt-5.4-mini. Both
checks only read, and they're free:

```bash
az login
python notebooks/lesson_3_1_architecture_map.py --regions eastus2 swedencentral uksouth
```

Under the design, you get one line for each region. Now read your subscription's quota for the same model:

```bash
python notebooks/lesson_3_1_architecture_map.py --quota eastus2 swedencentral uksouth
```

You get one line for each region and deployment type. These are two of ours, from December 18, 2026. A new subscription can
have less:

```text
eastus2 DataZoneStandard                     10 of 200 units in use
swedencentral DataZoneStandard                0 of 200 units in use
```

Run both commands again with a region close to you. This command lists every region's name:

```bash
az account list-locations --query "[?metadata.regionType=='Physical'].name" --output tsv
```

Then fill in what you found. You can type into the fields of the PDF:

| # | Region | Offers `DataZoneStandard`? | Units in use | Units in all |
|---|---|---|---|---|
| 1 | East US 2 | ________ | ________ | ________ |
| 2 | Sweden Central | ________ | ________ | ________ |
| 3 | Yours: ____________________ | ________ | ________ | ________ |

If your region doesn't offer `DataZoneStandard`, a Data Zone Standard deployment can't go there. If it does, but you have no
free units, you need more quota first.

## 4. Add the test environment

Requirement 2 asks for development, test and production, each in its own subscription. Our diagram shows only production, so
now you add the test environment.

1. Open the script in VS Code and find `RESOURCES`. Each row is one Foundry resource: a short name, the environment, the
   data zone and the region.
2. Decide what the test environment needs. Does it need both data zones? Which region has free quota?
3. Add one row for each Foundry resource you want, under the two that are there:

   ```python
   ("<short name>", "Test", "<data zone>", "<region>"),  # why: <your reason in one line>
   ```

   Every row needs a short name of its own, without spaces.
4. Save the file.

## 5. Draw the diagram

```bash
python notebooks/lesson_3_1_architecture_map.py --diagram architecture.md
```

The last line says `wrote architecture.md`. Open that file in VS Code, and then its preview: press **Ctrl+Shift+V** on Windows and
Linux, or **Cmd+Shift+V** on a Mac. You see one large box for each row of `RESOURCES`, so with one test row there are three.

Now check it against the requirements. Do all the boxes share one tenant and one pipeline? Does each data zone have its own
place to monitor? Do UK and EU travelers have a resource in Europe? And what would go wrong if the test environment sat in the production subscription?

Keep the script and `architecture.md`. The first project asks for the platform's layout again.

## 6. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named` and a name, `command not found: python`, or `can't open file` | Your environment is off, or you're not in the root of your fork. See section 1 |
| 2 | `No such file or directory`, and a path that starts with `Datasets` | Run `python generate_data.py` in the root of your fork (Lesson 1.5) |
| 3 | `Please run 'az login'` | Sign in with `az login`, then run the command again |
| 4 | `The Azure CLI isn't installed` | Follow section 2.3 of the Setup Guide, then open a new terminal |
| 5 | A long error with `NoRegisteredProviderFound` | Misspelled, or not offered there. The end of the message lists the regions you can use |
| 6 | `Azure lists no quota for gpt-5.4-mini here` | Pick another region |
| 7 | `SyntaxError`, `TypeError`, `NameError`, or `not enough values to unpack`, after your change | A row needs four texts in quotes, with commas between them, and a comma after the parenthesis |
| 8 | The preview says `Parse error`, or your test box is missing | Every short name must be different, and without spaces |
| 9 | The preview shows only text, no boxes | Update VS Code, or push the file and open it on GitHub |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
