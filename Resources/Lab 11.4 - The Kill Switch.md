<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 11.4: The Kill Switch

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 11.4

Check what each of Nexa Air's agents may touch against its brief, and refuse everything else twice: in the agent's host, and in the API. Then pull
the kill switch, and read the identities of your own agents. This lab costs nothing, and only section 6 needs Azure.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 5.5 |
| 2 | [Audit the grants](#2-audit-the-grants) | 11.4.4, 11.4.5 |
| 3 | [Deny by default, in the agent's host](#3-deny-by-default-in-the-agents-host) | 11.4.6 |
| 4 | [A token for each identity](#4-a-token-for-each-identity) | 11.4.6 |
| 5 | [Pull the kill switch](#5-pull-the-kill-switch) | 11.4.7 |
| 6 | [Read your agents' identities](#6-read-your-agents-identities) | 11.4.3 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran sections 2 to 5 on a Mac, on December 24, 2026. They call no model, and your data is the same as ours, so your results must be the same, too.
> On December 26, we ran the commands of section 6 on Azure, too. We tried nothing on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- Four scripts in `notebooks/` that start with `lesson_11_4_`, the file `nexa_air_api/governance.py`, and **the agent host of Lab 5.5**,
  `lesson_5_5_approvals_flow.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`. You don't
  need a result of Lab 5.5.
- Three terminal windows, from section 3 on: one for your commands, and two for the booking API.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 11.4 - The Kill Switch.md` in your fork.

## 2. Audit the grants

Four agents, four briefs. The briefs are in `Datasets/documents/engagement/`, and their names start with `agent-brief`. Read the one of the disruption agent,
above all its lines for tools and for what it may never do. Which rights on Nexa Air's systems does it need?

My answer: ________________________________________________________________

Now compare that with what its identity may really do:

```bash
python notebooks/lesson_11_4_agent_grants.py --save agent_grants.json
```

Open `agent_grants.json`, and fill in the table:

| # | What to look up | Yours |
|---|---|---|
| 1 | Scopes of all four agents together: count `grants_vs_brief` | ________________ |
| 2 | The scope that serves nothing in a brief | ________________ |
| 3 | How often it was used in 90 days: `activity` | ________________ |
| 4 | Scopes that write, and that the brief does need: `needed` | ________________ |

**Write the fix plan.** One line for each grant that you'd remove, with your reason. The script writes the grant as `identity:api:scope`, under `fix`:

| # | Remove | Because |
|---|---|---|
| 1 | ________________________________ | ________________________________ |

Then look at `oversight` in the file. It has each action of each agent, with its mode. Which actions wait for a person, and which agents have none of these?

My answer: ________________________________________________________________

## 3. Deny by default, in the agent's host

The host is your code around the agent, and it sees each call of a function tool before it runs. Open `check` in `notebooks/lesson_11_4_tool_gate.py`: three
questions, and a call runs only when all three get a yes. Try it on eight calls, and on every tool call of May's pilot:

```bash
python notebooks/lesson_11_4_tool_gate.py --save tool_gate.json
```

Would the fix plan have stopped any call that the pilot needed? How do you know?

My answer: ________________________________________________________________

**Now put the check into the host of Lab 5.5.** Work on a copy, so that the original stays as it is:

```bash
cp notebooks/lesson_5_5_approvals_flow.py notebooks/my_gated_host.py
```

Open `notebooks/my_gated_host.py` in your editor. Find the line `import agent_tools`, and put this line under it:

```python
import lesson_11_4_tool_gate as gate
```

Then find `def call(name, idempotency_key=None, **args):` in `booking_tools`. Put these three lines under it, before `attempts = []`. They're
indented by eight spaces, like the line after them:

```python
        ok, why = gate.check(gate.policy(), "disruption-agent", name, args)
        if not ok:
            return json.dumps({"error": f"refused by the host: {why}"})
```

**One test call for each oversight mode.** For that, the booking API has to run, with its new part for scopes, the crew roster and flight operations. If
it's still running from an earlier lab, stop it with `Ctrl+C`. Then open a **second terminal window** in the root of your fork, switch your environment on
there, and start it:

```bash
python -m nexa_air_api --with governance
```

It prints nothing, and that's right. Leave the window open. Back in your first window:

```bash
python notebooks/lesson_11_4_scoped_calls.py modes --host notebooks/my_gated_host.py
```

The first call can take half a minute, because the API reads its data then. The first part shows three calls: what the check says, and what the API says when a call goes around the host. The second part calls the four tools in your
copy, without a model:

| # | What to look up | Yours |
|---|---|---|
| 1 | "On its own": what the host says, and what the API says | ________________ |
| 2 | "After approval": what the host says, and what the API says | ________________ |
| 3 | "Never": what the host says, and what the API says | ________________ |
| 4 | Which of your host's tools ran, and which did your check refuse? | ________________ |

Your check refuses a harmless look-up, too: `get_refund_quote`. That's no mistake of yours. Look for it in `TOOLS`, in the gate's script. Why is it
refused, and what would you find out before you add it?

My answer: ________________________________________________________________

Run the last command again with `lesson_5_5_approvals_flow.py`, the host without your check. Who refuses the rebooking and the refund now?

My answer: ________________________________________________________________

Host and API both refuse. Why do you want both?

My answer: ________________________________________________________________

## 4. A token for each identity

Now the API's side. It gives each identity a token with only the scopes that it holds. Your second window has the API with the grants as they were exported. Open
a **third terminal window**, switch your environment on there, too, and start a second API, with your fix plan in it:

```bash
python -m nexa_air_api --with governance --port 8051 --revoke mi-disruption-agent:nexa-crew-api:crew-rosters.write
```

How many of the twelve identities will get a token that opens the crew roster?

My guess: ______ of 12

This asks for all twelve tokens, without the two APIs, and then makes seven calls:

```bash
python notebooks/lesson_11_4_scoped_calls.py local --save scoped_calls_local.json
```

And this sends the same seven calls over HTTP. `before` is the API in your second window, `after` the one in your third:

```bash
python notebooks/lesson_11_4_scoped_calls.py http --ops-log nexa_air_api_ops.jsonl --save scoped_calls.json
```

| # | The call | Status before the fix, yours | After, yours |
|---|---|---|---|
| 1 | The crew roster, as the disruption agent | ________________ | ________________ |
| 2 | The crew roster, as status updates | ________________ | |
| 3 | The crew roster, without a token | ________________ | |
| 4 | Flight operations, whoever asks | ________________ | |

What's the difference between the answers 401 and 403?

My answer: ________________________________________________________________

Flight operations keep a log of their own, `nexa_air_api_ops.jsonl` in the root of your fork. Open it. Who tried, and what's missing in the lines that
your tests in section 3 left there?

My answer: ________________________________________________________________

## 5. Pull the kill switch

Something is wrong with the disruption agent, and it has to stop now. In your third window, stop the API with `Ctrl+C`. Start it again, with the agent's
identity disabled:

```bash
python -m nexa_air_api --with governance --port 8052 --disable mi-disruption-agent
```

In your first window, run the drill. It asks for new tokens, and it also tries a token that was issued before:

```bash
python notebooks/lesson_11_4_scoped_calls.py switch --save kill_switch.json
```

| # | What to look up, on port 8052 | Yours |
|---|---|---|
| 1 | A new token for the disruption agent | ________________ |
| 2 | The crew roster, with its old token | ________________ |
| 3 | New tokens for the other three agents | ________________ |

Our mock checks the identity at every call, so row 2 stops at once. What does the lesson say about a real token of Microsoft Entra?

My answer: ________________________________________________________________

**Switch it on again.** Stop the API in your third window, start it without `--disable`, and run the drill once more. Is the access back?

```bash
python -m nexa_air_api --with governance --port 8052
```

A kill switch that nobody has tested isn't one. Write the line for Nexa Air's runbook: who pulls it, where, and how do you check that it worked?

My answer: ________________________________________________________________

Stop both APIs with `Ctrl+C`. You don't need them any more. The real switch stands in the Microsoft Entra admin center, on the page of the agent's
identity. You'll see it in section 6.

## 6. Read your agents' identities

Your own agents have identities, too. Set up your lab in Azure. If an earlier lab and its mini are still there, go to the endpoint variable. Setup can
take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and a new role can take up to ten minutes to
work. Deploy the mini. The agents name it, but you don't call it, so it costs nothing:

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

Make two small agents, and read what Foundry gave them:

```bash
python notebooks/lesson_11_4_read_identities.py make
python notebooks/lesson_11_4_read_identities.py read
```

Do the two agents share an identity, or a blueprint? The status can say `no status` for a new agent: then the service sent none.

My answer: ________________________________________________________________

What may such an identity touch in your subscription? Take one `principal_id` from the list, not a `client_id`:

```bash
az role assignment list --assignee <principal_id> --all --query "[].{role:roleDefinitionName, scope:scope}" --output table
```

Here, `scope` is a place again: where the role counts, as in Lesson 10.4. It isn't a permission like `bookings.read`.

An empty answer means that nobody has given it a role. Is that what you'd want for a new agent?

My answer: ________________________________________________________________

### The same in the Microsoft Entra admin center

Looking is free, and needs no admin role:

1. Open [entra.microsoft.com](https://entra.microsoft.com), with the account of your Azure subscription.
2. In the menu, open **Entra ID**, then **Agents**, and click **Agent identities**.
3. Click one of your two agents. What's its status, and which blueprint does it come from?

   My answer: ________________________________________________________________

4. Open **Access**. That's where you'd see the permissions that Entra has granted it. Are there any? ________
5. Look at **Disable**, but don't click it: this lab has pulled the switch of the mock API instead. In a company, a named role pulls this one.
6. In the menu, click **Agent blueprints**, and open the blueprint of your agent. The same button stands here. Whom would it stop?

   My answer: ________________________________________________________________

## 7. Clean up

Delete `notebooks/my_gated_host.py` by hand if you don't want to keep it. Then the two test agents:

```bash
python notebooks/lesson_11_4_read_identities.py cleanup
```

Are you going on with an earlier lab today? Then keep the lab: it costs nothing while it's idle. Otherwise delete the group `rg-ai103-lab` with everything in
it. Your files stay on your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `No module named 'nexa_air_api.governance'` | The file `nexa_air_api/governance.py` is missing. Never had it? Sync your fork, as in section 1. Renamed or deleted it? Run `git restore` with this path |
| 3 | `nothing answers at http://127.0.0.1:` and a port | The API for this port isn't running. See the section for the command that starts it |
| 4 | `issues no tokens: start it with --with governance` | The API runs without its new part. Stop it with `Ctrl+C`, and start it as in section 3 |
| 5 | `address already in use`, or on Windows `only one usage of each socket address` | An API from before still has this port. Find its window, and stop it with `Ctrl+C` |
| 6 | `IndentationError` or `NameError: name 'gate' is not defined` | Compare your copy with section 3: one line under `import agent_tools`, three lines with eight spaces under `def call` |
| 7 | `your host` shows `ran` for an action, or an error of the API in place of `refused by the host` | You ran the host without your check, or your three lines stand in the wrong function |
| 8 | `PermissionDenied`, 401 or 403, in section 6 | Your Foundry User role isn't working yet. Wait up to ten minutes |
| 9 | `none: this agent has no identity of its own` | Read again after a minute. Still none? The agent was made in an older way. The two of section 6 should have one |
| 10 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2. Does it say `715-123420`, "unusual activity"? Then Azure's automatic fraud protection stopped it. Wait some hours, or a day, and run the same command again. Don't delete and create things again: that can make it look worse. See row 4 of section 9 in Lab 3.3 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
