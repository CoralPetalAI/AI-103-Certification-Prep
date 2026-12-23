<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 2.1: The Service Map

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 2.1

Run the script from the lesson, change two of our choices, and check that your own Foundry can deploy the models.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Run the service map](#2-run-the-service-map) | 2.1.9 |
| 3 | [Change two choices](#3-change-two-choices) | 2.1.9 |
| 4 | [Check the models in your own Foundry](#4-check-the-models-in-your-own-foundry) | 2.1.9 |
| 5 | [Clean up](#5-clean-up) | 1.4.8 |
| 6 | [If something goes wrong](#6-if-something-goes-wrong) | Any time |

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_2_1_service_map.py`. If it isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then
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

## 2. Run the service map

```bash
python notebooks/lesson_2_1_service_map.py
```

The script reads the twelve requests from `Datasets/documents/engagement/request-catalog.md` and prints our choice for
each one. The last two lines count them by service and by job. Before you change anything, your counts should be the
lesson's: five requests go to Foundry Tools, four to a model, two to Foundry IQ, and one to Foundry Agent Service.

## 3. Change two choices

1. Open the script in VS Code and find `CHOICES`. Each row holds a request's number, the job, the Foundry service, and
   the specific model or tool.
2. Pick two requests you'd decide differently, and read them in full in the catalog. Requests 6 and 11 are a good place
   to look, because a model can do those jobs too.
3. Change both rows, and end each one with your reason:

   ```python
   6: ("<job>", "<service>", "<model or tool>"),  # why: <your reason in one line>
   ```

4. Save the file and run the script again. Your choices are in the table now, and the counts still add up
   to twelve.

A good reason names something the request needs: the same fields every time, an answer with its source, several steps
with tools, or a low cost at high volume. If your line would fit any of the twelve, make it sharper.

Did you choose a model that isn't in `MODELS`, the short list under `CHOICES`? Add it there, so that the next step checks
it too. For a model that answers in text, the capability is `chatCompletion`.

## 4. Check the models in your own Foundry

You cleaned up at the end of Lesson 1.4, so set up your lab again first. It's the same
step as in section 6 of the Setup Guide, and it can take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name`. Put it in this command:

```bash
python notebooks/lesson_2_1_service_map.py --models --name <name>
```

This step only reads. It deploys nothing and costs nothing. Under the table, you get one line for each model. These are
ours, from December 23, 2026:

```text
gpt-5.4                  deployable: yes  chatCompletion  version 2026-03-05
gpt-5.4-mini             deployable: yes  agentsV2  version 2026-03-17
gpt-image-2.6-flare      deployable: yes  imageGenerations  version 2026-11-04
text-embedding-3-small   deployable: yes  embeddings  version 1
```

Your versions can be different. If one of your lines says `NO`, find the request that needs this model, and choose
another one for it.

## 5. Clean up

Cleanup deletes the whole group `rg-ai103-lab` without asking:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

> [!TIP]
> Lab 2.2 needs the same setup. If you do it in the same sitting, clean up once, at the end of Lab 2.2.

## 6. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No such file or directory`, and a path that starts with `Datasets` | Go to the root of your fork. If there's no `Datasets` folder, run `python generate_data.py` (Lesson 1.5) |
| 2 | `list-models failed` | Copy the name again from the end of setup, and check that you're signed in: `az login` |
| 3 | `The Azure CLI isn't installed` | Follow section 2.3 of the Setup Guide, then open a new terminal |
| 4 | `command not found: python` | Your environment is off. Switch it on, as in section 1 |
| 5 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
