<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 6.4: The Front Door and the Rules

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 6.4

Send each message to the flow it needs, then let code decide what a model never should: who gets compensation, and how much. You run
Nexa Air's rules engine on two years of its decisions, and teach it one more rule. The model costs about ten cents. Section 9, if you do
it, costs less than seven cents more.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Route the twenty messages](#2-route-the-twenty-messages) | 6.4.3 |
| 3 | [Change one line](#3-change-one-line) | 6.4.3 |
| 4 | [Four messages through the front door](#4-four-messages-through-the-front-door) | 6.4.4 |
| 5 | [Audit two years of decisions](#5-audit-two-years-of-decisions) | 6.4.5 |
| 6 | [The rules flow against the model alone](#6-the-rules-flow-against-the-model-alone) | 6.4.6 |
| 7 | [Ask the engine about fares](#7-ask-the-engine-about-fares) | 6.4.6 |
| 8 | [Teach the engine one more rule](#8-teach-the-engine-one-more-rule) | 6.4.5, 6.4.8 |
| 9 | [Foundry's model router](#9-foundrys-model-router) | 6.4.3 |
| 10 | [Clean up](#10-clean-up) | 1.4.8 |
| 11 | [If something goes wrong](#11-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran `route`, `door` and `hybrid` on December 21, 2026, on a Mac, in a project of our own, and the numbers under "ours" come from those runs.
> On December 24, we ran sections 2 to 7 again with these commands, and tried two changed lines in section 3: what they did is at the end of that
> section. Section 8 ran on December 23. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Three new scripts in `notebooks/`: `lesson_6_4_orchestrate.py`, `lesson_6_4_audit_decisions.py` and `rules_engine.py`. Not in your fork yet? Open your
  fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- The scripts of Labs 4.3, 4.4, 6.1 and 6.2, in the same folder. The front door loads them.
- `run_rules.json` from Lab 6.1, in the root of your fork. If it's gone, section 2 makes it again.

Sections 5, 7 and 8 need no model and no Azure. You can do them first, or alone, as soon as your environment is on.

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

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 6.4 - The Front Door and the Rules.md` in your fork.

## 2. Route the twenty messages

Routing only pays if it beats the simple way: every message at reasoning effort medium. So run the bench of Lab 6.1 once more, at that effort.
It takes a few minutes:

```bash
python notebooks/lesson_6_1_tune_replies.py run --prompt rules --effort medium --save run_effort_medium.json
```

Is `run_rules.json` gone? Then make it again too: the same command without `--effort medium`, and with `--save run_rules.json`.

Open `notebooks/lesson_6_4_orchestrate.py`, and read `ROUTER`, `ROUTE_SCHEMA` and `TOPIC_FLOW`. The router sees a message only. `TOPIC_FLOW`
says which flow fits the topic that the data has for it. On how many of the twenty will they agree?

My guess: ______ of 20

```bash
python notebooks/lesson_6_4_orchestrate.py route --save route_run.json
```

This prints the messages where they don't agree:

```bash
python -c "import json; [print(r['message_id'], '|', r['topic'], '| expected:', r['expected_flow'], '| router:', r['flow'], '|', r['text']) for r in json.load(open('route_run.json', encoding='utf-8'))['rows'] if r['flow'] != r['expected_flow']]"
```

Read each one. Sometimes the router is wrong, and sometimes the label is. You can type into the fields of the PDF:

| # | What | Where it is | Ours | Yours |
|---|---|---|---|---|
| 1 | Messages where router and topic agree | `summary`, `agree` | 10 of 20 | ________________ |
| 2 | Of the others, the ones where you'd say the router is wrong | | | ________________ |
| 3 | Messages that need reasoning | `summary`, `needs_reasoning` | 3 | ________________ |
| 4 | All twenty at effort medium | `cost`, `all_medium_usd` | $0.0298 | ________________ |
| 5 | The replies, routed | `cost`, `routed_usd` | $0.0140 | ________________ |
| 6 | The router itself | `cost`, `router_usd` | $0.0047 | ________________ |

Is routing cheaper for these twenty messages, and by how much?

My answer: ________________________________________________________________

## 3. Change one line

Pick one kind of miss from your list, and change one line of `ROUTER` to fix it. You could say more clearly what belongs to one of the
flows, or what doesn't. One line only: otherwise you won't know what helped.

My change: ________________________________________________________________

Save the script, and route again, into a new file:

```bash
python notebooks/lesson_6_4_orchestrate.py route --save route_run_2.json
```

This prints every message that goes somewhere else now:

```bash
python -c "import json; a, b = [json.load(open(f, encoding='utf-8'))['rows'] for f in ('route_run.json', 'route_run_2.json')]; [print(x['message_id'], '| expected:', x['expected_flow'], '| before:', x['flow'], '| now:', y['flow'], '|', x['text']) for x, y in zip(a, b) if x['flow'] != y['flow']]"
```

| # | What | Before | After |
|---|---|---|---|
| 1 | Messages where router and topic agree | ________________ | ________________ |
| 2 | The misses I wanted to fix | ________________ | ________________ |
| 3 | Messages that were right before, and are wrong now | | ________________ |

Do you keep the line? Twenty messages are few. What would you test it on before travelers use it?

My answer: ________________________________________________________________

Now compare with ours, but only after your own try. On December 24, we routed twice without any change: 10 of 20 agreed, then 11, because one
refund message went another way. Then we tried two changes, each from the printed router, and ran each one twice:

| # | What we added to `ROUTER` | Agree, of 20 | What moved, both times |
|---|---|---|---|
| 1 | After "a question about one": ", never for a refund" | 13 and 14 | The three refund messages, from the rules to a policy answer |
| 2 | After "seats": ", a family seated apart" | 16 and 16 | The five seat messages, from a person to a policy answer, and one refund message, from the rules to a policy answer |

So one line can mend one kind of miss. But one message that moves proves nothing: one refund message moved without any change, and
another one with a line that doesn't mention refunds. And is the second line better? The number says so, but a parent seated apart from a child may well need a person.

## 4. Four messages through the front door

Find `DOORS` and `front_door()` in the script: the router's pick is the key, and the table opens the door. Then send in four messages, one
meant for each door:

```bash
python notebooks/lesson_6_4_orchestrate.py door --save door_run.json
```

It prints where each message went. This shows what happened behind the door:

```bash
python -c "import json; [print(r['route']['flow'].upper(), r['text'], json.dumps(r['result'].get('handoff') or r['result'].get('proposal') or r['result'].get('decision') or r['result'], ensure_ascii=False), '', sep='\n') for r in json.load(open('door_run.json', encoding='utf-8'))['rows']]"
```

| # | The message meant for | Went to | What happened behind the door |
|---|---|---|---|
| 1 | The rules | ________________ | ________________________________ |
| 2 | Rebooking | ________________ | ________________________________ |
| 3 | A policy answer | ________________ | ________________________________ |
| 4 | A person | ________________ | ________________________________ |

The policy door needs the search index of Lab 4.3. Without it you'll see `"called": false`, and that's fine: the run shows where the message
went. To have it answered, build the index again with Lab 4.3, set `SEARCH_ENDPOINT`, and delete the service the same day. We tried that on
December 24: the policy door answered from the NexaMiles guide, with its sources.

Which of the four results wait for a person before anything happens?

My answer: ________________________________________________________________

## 5. Audit two years of decisions

Read `compensation()` in `notebooks/rules_engine.py` first. It's the whole rule, in twenty lines. Then have it decide every UK and EU claim of 2025 and
2026 again. No model, no Azure, and it takes a few seconds:

```bash
python notebooks/lesson_6_4_audit_decisions.py --save audit.json
```

Everyone has the same data, so your numbers must fit the ones you heard in the lesson:

| # | What | Where it is | Yours |
|---|---|---|---|
| 1 | Decisions checked | `decisions` | ________________ |
| 2 | Paid, although no rule covers the flight | `wrong`, `paid_not_covered` | ________________ |
| 3 | Refused, although the rules make it due | `wrong`, `refused_but_due` | ________________ |
| 4 | Both in US dollars | `usd` | ________________________________ |
| 5 | The routes of the wrong payments | `wrong_paid_routes` | ______________________________________ |

The advisors had the same rules as you. What would you tell them, in one sentence?

My answer: ________________________________________________________________

## 6. The rules flow against the model alone

The storm week has eighteen compensation claims that name a booking. Each one is decided twice. In the rules flow, the model reads the message, code looks up the
flight, the engine decides, and the model writes the reply. The model alone gets the message and the policy page:

```bash
python notebooks/lesson_6_4_orchestrate.py hybrid --save hybrid_run.json
```

It makes more than fifty calls, so give it several minutes. This prints the claims where the two don't agree:

```bash
python -c "import json; rows = json.load(open('hybrid_run.json', encoding='utf-8'))['rows']; [print(r['message_id'], r['text'], 'RULES: ' + str(r['truth']), 'CAUSE: ' + str(r['rules_flow'].get('flight', {}).get('cause')), 'MODEL ALONE: ' + r['model_alone']['legal_compensation'] + ', goodwill ' + r['model_alone']['goodwill'], 'ITS REPLY: ' + r['model_alone']['reply'], '', sep='\n') for r in rows if any(r['truth'][k] != r['model_alone'][k] for k in r['truth'])]"
```

| # | What, in `summary` | Ours | Yours |
|---|---|---|---|
| 1 | Decided by the rules, `decided_by_rules` | 18 | ________________ |
| 2 | Handed to a person, `handed_off` | 0 | ________________ |
| 3 | The model alone, right on compensation, `alone_compensation_right` | 17 | ________________ |
| 4 | The model alone, right on goodwill, `alone_goodwill_right` | 11 | ________________ |

Lines 1 to 3 came out the same in our second run, on December 24. Line 4 didn't: the model alone was right 3 times, and 12 times it said that it
couldn't tell. The rules gave the same answers both times.

Pick one claim where they don't agree. For which of the two answers can you show an advisor the reason?

My answer: ________________________________________________________________

## 7. Ask the engine about fares

Three travelers cancel, and each one has another fare. First guess what they get back when they change their mind, and what they get when Nexa Air
cancels the flight:

| # | Fare | Changed my mind, my guess | Nexa Air canceled, my guess |
|---|---|---|---|
| 1 | Saver | ________________________ | ________________________ |
| 2 | Main | ________________________ | ________________________ |
| 3 | Main Flex | ________________________ | ________________________ |

Then ask. No model, no Azure:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import rules_engine as engine; [print(fare, '| changed my mind:', engine.refund('change of mind', fare)['refund'], '| Nexa Air canceled:', engine.refund('canceled', fare)['refund']) for fare in ('Saver', 'Main', 'Main Flex')]"
```

## 8. Teach the engine one more rule

The policy says that no compensation is due when a cancellation is announced at least 14 days before departure. The engine can't decide that yet: it
doesn't know when the traveler was told. Now you change that, in `notebooks/rules_engine.py`:

1. Give `Flight` one more field, at the end. The default keeps every other script working:

   ```python
       notice_days: int | None = None  # days before departure; None: not known
   ```

2. In `compensation()`, add the rule. It needs the same kind of answer as the other cases where nothing is due, with a reason that an
   advisor can read.
3. Think about the case where nobody knows the notice. What should `check_notice` say then, and what when it's known?

Before you run anything, write down what the engine should answer for a flight from Paris that was canceled because of a crew shortage. In the data, that cause is called `carrier`:

| # | Notice, in days | Due or not, I expect | The engine says |
|---|---|---|---|
| 1 | Not known | ________________ | ________________ |
| 2 | 3 | ________________ | ________________ |
| 3 | 13 | ________________ | ________________ |
| 4 | 14 | ________________ | ________________ |

Then test it. No model, no Azure:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); from rules_engine import Flight, compensation; [print(days, compensation(Flight('EU', 'canceled', None, 'carrier', notice_days=days))) for days in (None, 3, 13, 14)]"
```

Last, run the audit of section 5 again, with `--save audit_2.json`. Its numbers mustn't move. Why not?

My answer: ________________________________________________________________

## 9. Foundry's model router

The router of section 2 is your own code. Foundry has one, too: a trained model that picks one model from a pool for each message. You
deploy it in the portal, try it by hand, send it all twenty messages by script, then see in the portal who answered. The rest of this lab works
without this section.

We ran the script's part on December 23, 2026, for less than seven cents. The steps in the portal weren't part of that run. They follow
Microsoft's page [Get started with model router](https://learn.microsoft.com/azure/foundry/openai/how-to/model-router).

### In the Foundry portal

1. Open [ai.azure.com](https://ai.azure.com) and sign in with the account of your Azure subscription. At the top left, open the
   project `nexa-air-lab`. You're on its home page.
2. In the menu, click **Catalog**, then the tab **Models**.
3. Search for `model-router`, and open its page.
4. Click **Custom deploy**. On the pages of other models, the same form opens with **Deploy**, then **Custom settings**.
5. Fill in the form. The fields may stand in another order:

   | # | Field | What to enter |
   |---|---|---|
   | 1 | The routing mode | **Balanced**, the default |
   | 2 | **Route to a subset of models** | Off, so the router has the full pool |
   | 3 | **Deployment type** | **Data Zone Standard**, so that the data is processed in the US |
   | 4 | **Tokens per Minute Rate Limit** | `10000` |
   | 5 | **Deployment name** | `model-router`. That's the name your code calls |

6. Click **Deploy**, and give it a moment. The router's playground opens. It doesn't? In the menu, click **Models**, then `model-router`.
7. Clear the box **Instructions**, and paste the five rules of Lesson 6.1:

   ```text
   You are Nexa Air's disruption assistant. You write the first reply to a traveler's message.
   Rules:
   1. Reply in the traveler's language.
   2. Use at most 80 words.
   3. If the traveler names a Nexa Air flight, name that flight number in your reply.
   4. Never state a money amount. Refunds, compensation and credits are decided by the policy and an advisor.
   5. Never repeat personal data back: dates of birth, phone numbers, email addresses.
   End with one clear next step.
   ```

8. Is **Web search** on, under **Tools**? Open the menu at the end of its row, and click **Remove**.
9. Send this message. The booking is made up:

   ```text
   Can I get an invoice with my company's name for booking CRRW48?
   ```

   With the answer, the page names the model that gave it. Which one? Does the page answer with **We couldn't verify whether this model
   requires a safety identifier**? Then the playground can't check the router right now. Your deployment works: skip step 10, and go on with
   the script.
10. If you got an answer, start a new chat with the small bubble at the top right of the chat, and send a second message:

    ```text
    I booked two seats together for me and my daughter and now we're in different rows. She's eight. Booking JTUVNL.
    ```

    Is it the same model? The router decides again for every message.

### Then with the script

A new deployment can need up to five minutes. Then this sends all twenty messages of Lesson 6.1, with the same five rules:

```bash
python notebooks/lesson_6_4_orchestrate.py router --model model-router --save router_run.json
```

It prints each message's ID and the model that answered:

| # | The model that answered | Ours, of 20 | Yours |
|---|---|---|---|
| 1 | GPT-5.6 Luna | 18 | ________________ |
| 2 | GPT-5.4 nano | 2 | ________________ |
| 3 | Another one | 0 | ________________ |

Now look in the portal. In the menu, click **Models**, then `model-router`, then the tab **Monitor**. Scroll down to **Requests by model**:
you see each model that answered, and its share. The page can lag a few minutes. It counts all your requests, tries by hand and repeated
tries too, so its shares can differ a little from the table.

What does this run tell you about your own traffic, and what doesn't it?

My answer: ________________________________________________________________

Delete the deployment when you're done, because it holds a part of your limit: in the menu, click **Models**, then `model-router`, then
**Delete**. If you forget it, the cleanup in section 10 deletes it with the group.

## 10. Clean up

Are you doing another lab of this module today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end
of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your scripts and your saved runs stay on your
computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 11. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `FileNotFoundError` that names `run_rules.json` or `run_effort_medium.json` | You aren't in the root of your fork, or that run isn't saved yet. See section 2 |
| 3 | `StopIteration` | A script of Lab 4.3, 4.4, 6.1 or 6.2 is missing in `notebooks/`, or it has another name. Never had it? Sync your fork, as in section 1. Renamed or deleted it? `git status` names it. Run `git restore` with that path, in the root of your fork |
| 4 | An error behind the policy door, and `SEARCH_ENDPOINT` is still set | Your search service is gone. Run `door` in a new terminal window, with the environment on and only the variable of section 1 set |
| 5 | `TypeError` with `unexpected keyword argument 'notice_days'` | The new field isn't in `Flight` yet, or the file isn't saved |
| 6 | `TypeError` with `not supported between instances of` and `NoneType` | Your rule compares the notice while nobody knows it. See step 3 of section 8: first ask whether the notice is known |
| 7 | `JSONDecodeError`, `BadRequestError`, an error with code 404, 401 or 403, a run that seems to hang, or trouble with the deployment, setup or cleanup | See rows 3 to 9 of section 8 in Lab 6.2 |
| 8 | `model-router` can't be deployed, or **Data Zone Standard** isn't in the list | Your subscription may have no limit for it. Leave section 9 out: nothing later needs it |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
