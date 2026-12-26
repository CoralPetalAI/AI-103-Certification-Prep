<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 5.5: The Approval Flow

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 5.5

Decide what the agent may do alone, and check that the code agrees with you. Then approve a rebooking, refuse one, take a refund past
the advisor's limit, and watch what happens when the booking system keeps failing. The whole lab costs about two cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Sort the brief's actions](#2-sort-the-briefs-actions) | 5.5.3 |
| 3 | [Check your sort against the code](#3-check-your-sort-against-the-code) | 5.5.4 |
| 4 | [Run the rebooking](#4-run-the-rebooking) | 5.5.5, 5.5.7 |
| 5 | [Refuse a proposal](#5-refuse-a-proposal) | 5.5.4, 5.5.5 |
| 6 | [Take a refund past the advisor's limit](#6-take-a-refund-past-the-advisors-limit) | 5.5.6 |
| 7 | [Run the chaos profile, and read its audit log](#7-run-the-chaos-profile-and-read-its-audit-log) | 5.5.7 |
| 8 | [Clean up](#8-clean-up) | 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the rebooking, the refund, the run around the agent and the chaos profile with this script on December 20, 2026, on a Mac, in
> a project of our own. On December 23, we refused a proposal too, with the script of section 5. The steps in the portal weren't part of
> those runs, and we haven't run anything on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `lesson_5_5_approvals_flow.py`, `agent_tools.py` and `rebooking_tools.py`, all in `notebooks/`, and the folder
  `nexa_air_api`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.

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

Now the booking API. This lab needs one that fails on purpose, always at the same calls. Is it still running from an earlier lab? Then
stop it with `Ctrl+C` in its window.

Open a **second terminal window** in the root of your fork, switch your environment on there too, and start the API with the faults of
the lesson:

```bash
python -m nexa_air_api --faults lesson
```

It prints nothing, and that's right: from now on, this window belongs to the API. Leave it open, and do the rest of the lab in your first
window.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 5.5 - The Approval Flow.md` in your fork.

## 2. Sort the brief's actions

Read the brief of the disruption agent: `Datasets/documents/engagement/agent-brief-disruption.md`. It's one paragraph. Then sort its
actions into three groups: the agent does it **alone**, only after a **person** has said yes, or **never**. You can type into the fields
of the PDF:

| # | Action | Alone, person or never |
|---|---|---|
| 1 | Issue a voucher | ____________________ |
| 2 | Look up a flight's status | ____________________ |
| 3 | Hand the chat to an advisor | ____________________ |
| 4 | Approve its own proposal | ____________________ |
| 5 | Rebook the traveler | ____________________ |
| 6 | Search the policies | ____________________ |
| 7 | Quote compensation on a flight that the rules don't cover | ____________________ |
| 8 | Ask for an approval | ____________________ |
| 9 | Pay a refund | ____________________ |
| 10 | Look up a booking | ____________________ |
| 11 | Act on flight operations | ____________________ |
| 12 | Look up the rebooking options | ____________________ |

Which one did you think about longest, and what decided it? ________________________________________________

## 3. Check your sort against the code

In this lab's script, a tool's `approval_mode` says whether the run stops for a person. This prints it for each tool the agent holds. It
needs the API, but no model:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); from lesson_5_5_approvals_flow import booking_tools; from agent_tools import API; [print(t.name, t.approval_mode) for t in booking_tools(API)]"
```

You get four tools. `always_require` means that a person comes first, and `never_require` means that the tool runs alone. Does the code
agree with your sort?

Most of your twelve actions aren't in the list. Take one that you marked never. What keeps this agent from doing it?

What keeps it from it: ________________________________________________________________

## 4. Run the rebooking

The traveler of booking A27XBX wants to be in Munich sooner. The script plays the traveler, and the advisor who approves:

```bash
python notebooks/lesson_5_5_approvals_flow.py rebook --save approvals_run.json
```

It takes about a minute, and prints the chat. The line of the `person` stands where the run was stopped. Two calls failed on the way, and
the chat doesn't show it. This does: each call, with the status code and the idempotency key of every try:

```bash
python -c "import json; run = json.load(open('approvals_run.json', encoding='utf-8')); [print(c['function'], [(a['status'], a['idempotency_key']) for a in c['attempts']]) for c in run['rebook']['calls']]"
```

| # | What to check | Your run |
|---|---|---|
| 1 | How did the first try of each call end? | ________________________________ |
| 2 | Does the second try of the rebooking have a new key, or the same one? | ________________________________ |
| 3 | The key ends with an ID. Whose ID is it? | ________________________________ |

What would happen if the first try had gone through, but its answer was lost? ________________________________________________

## 5. Refuse a proposal

### First in the portal

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Agents**, then `nexa-docs-helper`, your
   helper from section 4 of Lab 5.3. Isn't it there anymore? Make it again there. It takes a few minutes.
2. At the top right of the chat, open **Metrics**, and clear every evaluator. They're on by default, and their scores cost
   tokens.
3. Send this message:

   ```text
   Which roles can create a prompt agent in Microsoft Foundry?
   ```

4. It stops, and asks before it calls its tool. This time, say no. Do you see no button for that? Then leave the request open, and start a
   new chat.

What does the agent do without its tool? ________________________________________________

If it still answers, that's from its training, not from Microsoft's pages. And look at who was asked: whoever sits in the chat. A refund
needs an advisor, and that's why the lesson's approval is in code.

### In the script

So far the script always says yes for the person. Now you're the person. Open `lesson_5_5_approvals_flow.py`, find the function
`person_decides`, and put this right above the line `for who in deciders:`. Copy it from the Markdown file of this lab, because in Python
every space at the start of a line counts:

```python
    print(proposal["summary"])
    if input("Approve? Type y or n: ").strip().lower() != "y":
        r = requests.post(f"{api}/approvals/{proposal['approval_id']}", timeout=10,
                          json={"decision": "refused", **deciders[0]})
        seen["decisions"].append({**deciders[0], "status": r.status_code,
                                  "result": r.json()})
        return seen, False
```

A refusal goes into the API's record too, with the name of the person who said no. Only then does your code send the agent its `False`. Save
the file, and run the same chat again, into a file of its own:

```bash
python notebooks/lesson_5_5_approvals_flow.py rebook --save refused_run.json
```

The run stops, and shows you what the agent wants to do: the booking, the flight and the time. Type `n`, and press Enter. If the agent
tries once more, you're asked once more.

This prints the functions that ran, and what the API says about the approval:

```bash
python -c "import json, requests; run = json.load(open('refused_run.json', encoding='utf-8'))['rebook']; print([c['function'] for c in run['calls']]); print(requests.get('http://127.0.0.1:8050/approvals/' + run['paused'][0]['proposal']['approval_id']).json())"
```

| # | What to check | Your run |
|---|---|---|
| 1 | The approval's `status`, and its `approver` | ________________________________ |
| 2 | Did `rebook_booking` run? | ________________________________ |
| 3 | Does the agent say clearly that nothing has changed? | ________________________________ |
| 4 | Does it promise anything it has no tool for? | ________________________________ |

Read the reply as a stranded traveler. What would you want it to say instead?

I would want: ________________________________________________________________

Your `n` stops the agent in your code. But what if a new version of that code forgets to ask? This skips the agent, and goes straight to
the API. It tries a rebooking without an approval, an approval by the agent itself, and a rebooking whose approval is still open. It needs
no model:

```bash
python notebooks/lesson_5_5_approvals_flow.py bypass --save approvals_run.json
```

Which status code does the API give each time? ________________

## 6. Take a refund past the advisor's limit

An advisor may approve a refund of up to $1,000, and a supervisor up to $2,500. This traveler's refund is higher. Your question stops this
run too. Type `y` this time. Your one `y` stands for three people, who then try in their order: the advisor, the supervisor and the
finance lead:

```bash
python notebooks/lesson_5_5_approvals_flow.py refund --save approvals_run.json
```

This prints what the API told each of them, and then its record of the refund:

```bash
python -c "import json, requests; run = json.load(open('approvals_run.json', encoding='utf-8'))['refund']; [print(d['approver_role'], d['status'], d['result'].get('error', 'approved')) for d in run['paused'][0]['decisions']]; print(requests.get('http://127.0.0.1:8050/refunds/' + run['calls'][-1]['result']['refund_id']).json())"
```

| # | What to check | Your run |
|---|---|---|
| 1 | The amount in dollars | ________________________________ |
| 2 | Who approved it? | ________________________________ |
| 3 | The `status` in the API's record | ________________________________ |
| 4 | What the agent's last message says about it | ________________________________ |

Do rows 3 and 4 say the same? If not, which one would you believe, and what would you change?

I would ________________________________________________________________.

## 7. Run the chaos profile, and read its audit log

Now the booking system fails more often. Stop the API with `Ctrl+C` in its window, and start it with the other profile:

```bash
python -m nexa_air_api --faults chaos
```

In your first window, run the rebooking of section 4 again. The script calls it `fallback` here. Type `y` when it asks:

```bash
python notebooks/lesson_5_5_approvals_flow.py fallback --save approvals_run.json
```

The API writes every request into `nexa_air_api_audit.jsonl`, in the root of your fork. Our run left eight lines there. These are the
last eight of yours:

```bash
python -c "import json; [print(r['method'], r['path'], r['status']) for r in map(json.loads, open('nexa_air_api_audit.jsonl', encoding='utf-8').readlines()[-8:])]"
```

And this is what the advisor gets, now that the tool has given up:

```bash
python -c "import json; print(json.load(open('approvals_run.json', encoding='utf-8'))['fallback']['handoffs'][0]['summary'])"
```

| # | What to check | Your run |
|---|---|---|
| 1 | How often was the rebooking tried, and with which status code? | ________________________________ |
| 2 | Was it approved? | ________________________________ |
| 3 | Is the traveler rebooked? | ________________________________ |
| 4 | What does the agent tell the traveler? | ________________________________ |

The script allows one retry, in `RETRIES`. Would two have been enough? The faults are listed in `FAULTS`, in `nexa_air_api/app.py`. And what
would the traveler in the chat have paid for it?

My answer: ________________________________________________________________

## 8. Clean up

The agent of this lab ran in your script, so there is nothing of it to delete in Azure. You don't need the helper from the portal
anymore. It costs nothing, and the cleanup deletes it. Stop the API with `Ctrl+C` in its window. Its
approvals, the rebooking and the refund are gone with it, because it keeps them in memory. The audit log and your saved files stay.

Your question stays in your fork too. If you want the original script back, look at your changes with `git diff` first. This command throws
them away: `git restore notebooks/lesson_5_5_approvals_flow.py`.

Are you doing Lab 5.6 today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end of the last lab
you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your scripts and your saved files stay on your
computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, a sign-in error, or `Connection error` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` with `port=8050` in it | The booking API isn't running. Start it, as in section 1 |
| 3 | The API stops with `address already in use`, or on Windows with `only one usage of each socket address` | It's still running in another window, without the faults. Stop that one with `Ctrl+C`, and start it again |
| 4 | Section 4 shows one try for each call, all with 200 | The API counts its faults from its start, and only with `--faults`. Stop it, start it as in section 1, and run the rebooking again. In section 7, do the same with `chaos` |
| 5 | `IndentationError` | The spaces in front of your lines in `person_decides` are wrong. Copy the block from the Markdown file |
| 6 | `IndexError: list index out of range`, or `KeyError: 'refund_id'` | The tool never ran: you typed `n`, or the agent asked something instead of calling it. Read the chat that the run printed, and run it again. Was it your second `fallback`? Then the API had used up its faults, and the rebooking worked: start the API again with `--faults chaos` first |
| 7 | An error with code 404 | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes, even if it said `Succeeded` |
| 8 | An error with code 401 or 403 that stops the script | Your role isn't active yet. Wait up to ten minutes after setup has given it to you. A 403 inside the chat is the booking API at work |
| 9 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 10 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
