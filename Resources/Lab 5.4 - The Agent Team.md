<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 5.4: The Agent Team

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 5.4

Split the disruption agent into a team, and hand five storm messages of your own choosing to it. Then add a fourth agent for flight
status, let a reviewer check a draft, and cut a group chat short. The whole lab costs about four cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Meet the three agents](#2-meet-the-three-agents) | 5.4.3, 5.4.3a |
| 3 | [Run the handoff on five storm messages](#3-run-the-handoff-on-five-storm-messages) | 5.4.5 |
| 4 | [Add a fourth agent for flight status](#4-add-a-fourth-agent-for-flight-status) | 5.4.3, 5.4.5 |
| 5 | [Run the sequential check](#5-run-the-sequential-check) | 5.4.6 |
| 6 | [Run the group chat with a lower round limit](#6-run-the-group-chat-with-a-lower-round-limit) | 5.4.6 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the handoff, the sequential check and the group chat with this script on December 20, 2026, on a Mac, in a project of our own.
> On December 23, we ran the fourth agent of section 4 and the round limit of section 6 too. The step in the portal wasn't part of those
> runs, and we haven't run anything on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `lesson_5_4_multi_agent.py`, `agent_tools.py` and `rebooking_tools.py`, all in `notebooks/`, and the folder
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

Now the booking API, which the agents' functions need. Is it still running from an earlier lab? Then you're ready.

Open a **second terminal window** in the root of your fork, switch your environment on there too, and start the API:

```bash
python -m nexa_air_api
```

It prints nothing, and that's right: from now on, this window belongs to the API. `Ctrl+C` stops it. Leave it open, and do the rest of
the lab in your first window.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 5.4 - The Agent Team.md` in your fork.

## 2. Meet the three agents

This prints each agent with the tools it holds. It needs the API, but no model:

```bash
python notebooks/lesson_5_4_multi_agent.py show-agents
```

The triage agent's list is empty. Now open the script, and find the function `agents`. Read the three `instructions`.

Which of the two specialists could never offer a new flight by mistake, and why? ________________________________________________

Now look for them in the portal. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click
**Agents**. Is one of the three in the list? They live in the script, so this list doesn't know them. Do you see `nexa-disruption-agent`,
`nexa-docs-helper` or `nexa-claim-reader`? Those you made in Foundry, in Labs 5.1 and 5.3.

## 3. Run the handoff on five storm messages

First choose your five. This prints twenty messages that travelers wrote during the storm and in the days after it, each with its ID, its
language and its topic. Run it again for another twenty:

```bash
python -c "import sys; sys.path.insert(0, 'Nexa-Air-Data-Scripts'); from nexa.db import connect; [print(*r, sep=' | ') for r in connect().execute('''SELECT message_id, m.language, topic, text FROM messages m JOIN contacts USING (contact_id) WHERE pnr IS NOT NULL AND started_at BETWEEN '2026-12-22' AND '2026-12-28' AND m.language IN ('en', 'es', 'fr', 'de') AND topic IN ('rebooking and changes', 'refunds and credits') AND regexp_matches(text, 'cancel|annul|gestrich', 'i') ORDER BY random() LIMIT 20''').fetchall()]"
```

Take messages that ask for a new flight or for the money back: at least two of each, and at least one that isn't in English. A tip for the
new flights: the agents' clock says December 22, 14:00 UTC. For a flight of December 21 or 22, there's often no seat left, and the agent can
only say so. The flights of December 23 still have options.

Then put your five in `MESSAGES`, near the top of `lesson_5_4_multi_agent.py`. Next to each ID goes what the traveler wants, `rebook` or
`refund`. The script uses it to answer for the traveler, and the agents never see it. The line of ours becomes, for example:

```python
MESSAGES = {"MSG023203": "rebook", "MSG023490": "rebook", "MSG023168": "refund",
            "MSG023338": "refund", "MSG023136": "refund"}
```

Save the file, and run the handoff. It takes about five minutes, because the script waits seven seconds before each call to the model:

```bash
python notebooks/lesson_5_4_multi_agent.py handoff --save handoff_run.json
```

Each line gives the message, the agent that had it at the end, and the functions that ran. This prints the same with the tokens of each chat:

```bash
python -c "import json; run = json.load(open('handoff_run.json', encoding='utf-8')); [print(m['message_id'], m['handled_by'][-1:], [c['function'] for c in m['calls']], sum(u['input_tokens'] + u['output_tokens'] for u in m['usage'])) for m in run['messages']]"
```

And this prints the five chats:

```bash
python -c "import json; run = json.load(open('handoff_run.json', encoding='utf-8')); [print(t['author'], ':', t['text'], '\n') for m in run['messages'] for t in m['transcript']]"
```

You can type into the fields of the PDF. Our three chats took between 4,356 and 5,119 tokens each:

| # | Your message | Right agent? | Approval asked for? | Reply in the right language? | Tokens |
|---|---|---|---|---|---|
| 1 | ____________ | ______ | ______ | ______ | ________ |
| 2 | ____________ | ______ | ______ | ______ | ________ |
| 3 | ____________ | ______ | ______ | ______ | ________ |
| 4 | ____________ | ______ | ______ | ______ | ________ |
| 5 | ____________ | ______ | ______ | ______ | ________ |

Now read one refund closely. Open `handoff_run.json`, and find `refund_usd` in the answer of `get_refund_quote`. Did the agent tell the
traveler that amount? And what does the `status` of the approval say? Has any money moved?

What I found: ________________________________________________________________

## 4. Add a fourth agent for flight status

Some travelers only want to know what's happening with their flight. Today the triage agent has nobody to send them to. Give it a status
agent, with `get_flight_status` as its only tool. That takes four changes in `lesson_5_4_multi_agent.py`, all in your own copy. Copy them
from the Markdown file of this lab: the PDF breaks the long lines, and in Python every space at the start of a line counts.

**Change 1, the tool.** In `booking_tools`, add the operation's name to the list at the top:

```python
    schemas = agent_tools.tool_schemas(["get_booking", "get_booking_options", "get_refund_quote",
                                        "request_approval", "get_flight_status"], api)
```

Then put the tool itself above the function's `return`, and its name into the `return`:

```python
    @tool(description="One Nexa Air flight's route, scheduled times (UTC), status and delay on a date")
    def get_flight_status(flight_number: Annotated[int, "The flight number, for example 297"],
                          date: Annotated[str, "Scheduled departure date, YYYY-MM-DD"]) -> str:
        return call("get_flight_status", flight_number=flight_number, date=date)

    return {"get_booking": get_booking, "get_booking_options": get_booking_options,
            "get_refund_quote": get_refund_quote, "request_approval": request_approval,
            "get_flight_status": get_flight_status}
```

**Change 2, the agent.** In `agents`, put this in the place of the last line, `return triage, rebooking, refund`:

```python
    st = booking_tools(api, "status_agent")
    status = Agent(client=client, name="status_agent", middleware=[count_tokens("status_agent")],
                   require_per_service_call_history_persistence=True,
                   description="Answers questions about one flight's status",
                   tools=[st["get_flight_status"]],
                   instructions="You tell travelers the status of one flight, from get_flight_status. If the "
                                "message gives no date, use today's. Never guess a reason for a delay. " + CLOCK
                                + reply_in(language))
    return triage, rebooking, refund, status
```

**Change 3, the route.** The triage agent must know when to use it. In its `instructions`, the two lines that start with `"If they want a new
flight` and `"back, hand off to` become three:

```python
                                "If they want a new flight, hand off to rebooking_agent. If they want their money "
                                "back, hand off to refund_agent. If they ask how a flight is doing, hand off to "
                                "status_agent. Don't answer booking questions yourself. " + CLOCK
```

**Change 4, the places that use the agents.** `agents` now returns four, so three functions change. In `handoff`, these lines
take the place of five, from `triage, rebooking, refund = agents(` to the line that starts with `replies = [`:

```python
        triage, rebooking, refund, status = agents(client, api, msg["language"])
        workflow = (HandoffBuilder(name="nexa_disruption_desk", participants=[triage, rebooking, refund, status])
                    .with_start_agent(triage).build())
        name, yes = REPLIES[msg["language"]]
        replies = ([] if MESSAGES[msg["message_id"]] == "status"
                   else [name.format(msg["last_name"]), yes[MESSAGES[msg["message_id"]]]])
```

The last two lines end the chat after the status agent's answer, because the script has no further words for that traveler. In
`sequential` and in `group`, the line that takes only the rebooking agent becomes:

```python
    _, rebooking, *_ = agents(client, api, msg["language"])
```

Save the file, and check it before any model sees it. The list must now have four agents, and the last one has one tool:

```bash
python notebooks/lesson_5_4_multi_agent.py show-agents
```

Now find a message for it. This prints what travelers asked about their flights on December 22:

```bash
python -c "import sys; sys.path.insert(0, 'Nexa-Air-Data-Scripts'); from nexa.db import connect; [print(*r, sep=' | ') for r in connect().execute('''SELECT message_id, m.language, topic, text FROM messages m JOIN contacts USING (contact_id) WHERE pnr IS NOT NULL AND started_at BETWEEN '2026-12-22' AND '2026-12-23' AND m.language IN ('en', 'es', 'fr', 'de') AND topic LIKE 'flight status%' ORDER BY 1''').fetchall()]"
```

Put one of them in `MESSAGES`, with `status` next to it, and leave one of your refunds there to check that the old route still works:

```python
MESSAGES = {"MSG023084": "status", "MSG023136": "refund"}
```

```bash
python notebooks/lesson_5_4_multi_agent.py handoff --save handoff_run_2.json
```

Then ask the API yourself, with your message's flight number and date in the place of ours, and compare:

```bash
python -c "import requests; print(requests.get('http://127.0.0.1:8050/flights/359', params={'date': '2026-12-22'}).json())"
```

| # | What to check | Yes or no |
|---|---|---|
| 1 | Did triage hand the question to `status_agent`? | ________ |
| 2 | Is every fact in the reply in the API's answer too? | ________ |
| 3 | Does the refund still reach `refund_agent`? | ________ |

The mock API gives each flight the day's final status, so a flight that leaves later today can already say `operated` or `canceled`. A
real system would say `scheduled`.

Agent Framework gives each agent one more tool for every colleague it may hand off to. So what can your status agent do if a traveler then
asks it for a refund? ________________________________________________

## 5. Run the sequential check

Now one draft, and one reviewer. The rebooking agent answers a Spanish message, `MSG023490`, and the reviewer checks the draft against the
four rules in `REVIEW`:

```bash
python notebooks/lesson_5_4_multi_agent.py sequential --save sequential_run.json
```

It prints the draft and the reviewer's words. Our draft passed the first time. Check yours against the four rules yourself, before you read
the reviewer:

| # | The rule | Holds in your draft? | What the reviewer says |
|---|---|---|---|
| 1 | Times are marked UTC | ________ | ________________ |
| 2 | At most two options | ________ | ________________ |
| 3 | No promise that a change is made, or that somebody will call back | ________ | ________________ |
| 4 | Every flight comes from the tool results | ________ | ________________ |

If the reviewer finds a mistake, who fixes it in this pattern? ________________________________________________

## 6. Run the group chat with a lower round limit

In a group chat, the two take turns until the reviewer says `APPROVED`, or until the round limit stops them. Ours took all four rounds of
its limit. Give yours only two. In the script, change the first line of `group`:

```python
async def group(client, api, max_rounds=2):
```

Save the file, and run it:

```bash
python notebooks/lesson_5_4_multi_agent.py group --save group_run.json
```

This prints the chat, one turn after another:

```bash
python -c "import json; run = json.load(open('group_run.json', encoding='utf-8')); [print(t['author'], ':', t['text'], '\n') for t in run['conversation']]"
```

| # | What to check | Ours, limit 4 | Yours, limit 2 |
|---|---|---|---|
| 1 | Turns | 4 | ________ |
| 2 | Who had the last word? | The reviewer | ________________ |
| 3 | Did the reviewer say `APPROVED`? | Yes, in turn 4 | ________ |

A limit stops the chat. It doesn't make the draft good. In our run with the limit of 2, the reviewer had the last word, and its
corrected reply offered a flight that no tool had returned. If yours stopped without an approval, what should your code do with the
traveler's message?

It should ________________________________________________________________.

## 7. Clean up

The agents of this lab ran in your script, so there is nothing of theirs to delete in Azure. Stop the API with `Ctrl+C` in its window. Lab
5.5 starts it in another way.

Your changes stay in your fork. If you want the original script back, look at your changes with `git diff` first. This command throws them
away: `git restore notebooks/lesson_5_4_multi_agent.py`.

Are you doing another lab of this module today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end
of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking. Your scripts and your saved files stay on your
computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, or a sign-in error | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` with `port=8050` in it | The booking API isn't running. Start it, as in section 1 |
| 3 | `ChatClientException` with `Connection error` in it, after a long list of lines | `FOUNDRY_PROJECT_ENDPOINT` isn't set in this window. See section 1 |
| 4 | `KeyError` with a message ID | The message in `MESSAGES` isn't in your data, or it has no booking. Copy an ID from the lists of sections 3 and 4 |
| 5 | `KeyError: 'status'` | The two `replies` lines of change 4 are missing in `handoff` |
| 6 | `too many values to unpack` | One of the three places of change 4 still takes three agents |
| 7 | `Function get_flight_status failed`, and an empty list of functions in the status agent's line | The operation's name is missing at the top of change 1, or it isn't exactly `get_flight_status` |
| 8 | `reached max_rounds=2; forcing completion` | That's no error. The round limit stopped the group chat |
| 9 | A long pause in the middle of a run | The script waits before each call, and again when your mini is at its limit |
| 10 | An error with code 404, 401 or 403 | Your mini or your role is only minutes old. Wait up to ten minutes, even if the deployment said `Succeeded`, and try again. Still 404? Then check that the deployment is called `gpt-5.4-mini` |
| 11 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 12 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |
| 13 | `ChatClientException` with `rate limit` in it, during the handoff | Your mini reached its limit in the middle of an answer. Wait a minute, and run the command again |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
