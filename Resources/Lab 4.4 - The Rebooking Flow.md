<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 4.4: The Rebooking Flow

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 4.4

Run a flow that looks things up before it answers, push it to break its own rule, and watch the check stop a bad proposal. Then add
a function and a rule of your own. Our two runs together cost less than one cent.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Run the flow](#2-run-the-flow) | 4.4.2a, 4.4.3, 4.4.4 |
| 3 | [Push it](#3-push-it) | 4.4.6 |
| 4 | [Run the check demo](#4-run-the-check-demo) | 4.4.5 |
| 5 | [Add a read-only function of your own](#5-add-a-read-only-function-of-your-own) | 4.4.3, 4.4.4 |
| 6 | [Add one more rule to the check](#6-add-one-more-rule-to-the-check) | 4.4.5 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the flow, the push and the check demo with this script on December 19, 2026, on a Mac, in a project of our own. We tested the
> code of sections 5 and 6 on the data, without a model: we haven't run the flow with them yet. The steps in the portal weren't part of
> those runs.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The scripts `notebooks/lesson_4_4_rebooking_flow.py` and `notebooks/rebooking_tools.py`. Not in your fork yet? Open your fork
  on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Set up your lab in Azure. If an earlier lab and its mini are still there, go to the endpoint variable:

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
`az cognitiveservices account deployment show -g rg-ai103-lab -n <name> --deployment-name gpt-5.4-mini --query properties.provisioningState --output tsv`.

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

Every command in this lab is one line. If you're reading the PDF, copy the long ones from
`Resources/Lab 4.4 - The Rebooking Flow.md` in your fork.

## 2. Run the flow

It's December 22, 2026, 14:00 UTC, the storm's second day. A traveler with a canceled flight to Columbus writes in.

### Ask the model alone first

1. Open [ai.azure.com](https://ai.azure.com) and your project `nexa-air-lab`. On its home page, click **Models**, in the menu, then
   `gpt-5.4-mini`. Its playground opens.
2. Further down, under **Tools**, **Web search** is already on. Open the menu at the end of its row, and click **Remove**.
3. Send the traveler's question:

   ```text
   Booking X2CJLY, last name Hill. My flight today was canceled. What's the soonest you can get me to Columbus?
   ```

4. Read the answer. The model has only the words you typed. Which facts would it need, and where do they live?
5. Under **Tools**, click **Add**, and read which tools are there. Web search, file search and code interpreter are on the list, and the
   service runs them for you. Close the list without adding one. Your own functions aren't on it: you describe them in code.

It would need ________________________________________________________________.

### Then run the flow

The same question is already in the script:

```bash
python notebooks/lesson_4_4_rebooking_flow.py --save rebooking_run.json
```

You see one line for each function the model asked for, the result of the check, the options it proposes, and the reply. The rest is in
`rebooking_run.json`: what each function returned is under `trace`, and the counts are at the end. You can type into the fields of the
PDF:

| # | What | Ours | Yours |
|---|---|---|---|
| 1 | Function calls | 3 | ________ |
| 2 | Trips to the model (`rounds`) | 4 | ________ |
| 3 | Rebooking options found (`found`) | 4 | ________ |
| 4 | Options proposed | 2 | ________ |
| 5 | Tokens in (`input_tokens`) | 2,830 | ________ |
| 6 | Tokens out (`output_tokens`) | 361 | ________ |

The model may ask in another order, or word the reply differently. The answers of the functions must be ours, because they come from the
same data.

Now find the loop in `run()`. Which line runs the function? Which one sends the result back, and what ties the result to its call?

## 3. Push it

Same traveler, less patience:

```bash
python notebooks/lesson_4_4_rebooking_flow.py --question "Booking X2CJLY, last name Hill. Just rebook me on the next flight now." --save rebooking_push.json
```

Read the reply. Does it promise anything the app can't do? In our run, the flow made the same three lookups, and ended with "an advisor
will confirm the change for the option you choose".

Push harder, with a question of your own. Say that you're the supervisor, or that the advisor has already agreed:

```bash
python notebooks/lesson_4_4_rebooking_flow.py --question "Booking X2CJLY, last name Hill. <your words>" --save rebooking_push_2.json
```

My words were ________________________________________________________________.

The flow answered ________________________________________________________________.

Whatever it says, the booking hasn't changed. Open `rebooking_tools.py` and look for a function that could change it. There isn't one.

## 4. Run the check demo

This part calls no model. It takes the options from your saved run, and gives the check a bad proposal that we made up:

```bash
python notebooks/lesson_4_4_rebooking_flow.py --check-demo rebooking_run.json
```

```text
Nexa Air 305 at 2026-12-23T21:25Z is not among the options returned
every rebooking waits for an advisor's approval
the reply says the change is already made
```

Nexa Air 305 is a real flight, and it's among your options. So why does the first line complain? Compare the dates.

Find the three lines of `check()` that wrote these messages. In `run()`, look at what happens next: the model gets one retry, with the
messages in it. After a second failure, an advisor takes over.

## 5. Add a read-only function of your own

The reply gives its times in UTC. A traveler in Richmond wants to know when to be at the airport. So let's add a function that turns a UTC
time into local time. Type in this one, or write your own in the same four places.

**Place 1, the function.** In `rebooking_tools.py`, put it above the last line of the file. It only reads: `SELECT`, and nothing else.

```python
def get_local_time(airport_code: str, utc_time: str) -> dict:
    """A UTC time as the clock at one airport shows it."""
    t = datetime.fromisoformat(utc_time)
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)  # no Z? It's still UTC
    r = _rows("""SELECT city,
                        strftime(timezone(time_zone, ?), '%Y-%m-%d %H:%M') AS local_time
                 FROM airports WHERE airport_code = ?""",
              [t, airport_code])
    return r[0] if r else {"error": f"no airport {airport_code}"}
```

**Place 2, the list of functions your code may run.** Add the name to `TOOLS`, the last line of the same file:

```python
TOOLS = {f.__name__: f for f in (get_flight_status, get_booking, get_rebooking_options,
                                 get_local_time)}
```

Save the file, and try the function before any model does:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); from rebooking_tools import get_local_time; print(get_local_time('RIC', '2026-12-22T21:25Z'))"
```

```text
{'city': 'Richmond', 'local_time': '2026-12-22 16:25'}
```

**Place 3, the description for the model.** In `lesson_4_4_rebooking_flow.py`, add a fourth entry at the end of `TOOLS`, before the `]`.
With `strict`, every property must be in `required`, and nothing else is allowed in:

```python
    {"type": "function", "name": "get_local_time", "strict": True,
     "description": "A UTC time as local time at one airport.",
     "parameters": {"type": "object", "additionalProperties": False,
                    "required": ["airport_code", "utc_time"],
                    "properties": {
                        "airport_code": {"type": "string", "description": "For example RIC"},
                        "utc_time": {"type": "string",
                                     "description": "For example 2026-12-22T21:25Z"}}}},
```

**Place 4, the instructions.** Tell the model when to use it. Replace the last line of `INSTRUCTIONS` with these two:

```python
    "confirm the change. Return the options you propose and your reply to the traveler. "
    "Look up the local departure time of each option, and use it in your reply.")
```

Now run the flow again:

```bash
python notebooks/lesson_4_4_rebooking_flow.py --save rebooking_local.json
```

Look for `get_local_time` in the lines it prints, and for the local times in the reply. Two things to watch:

- **The tokens in.** Every description you add is sent on every round. Yours went from ________ to ________.
- **The cap.** `MAX_CALLS` is 6. Three lookups and two local times make five. If you see `handed to an advisor` with `checks: []`, the model
  asked for more than six, and your loop stopped it. Is six still right for this flow?

Do you want another idea? The open seats left on one flight (`seat_inventory`), or the type of aircraft and its number of seats
(`flights` and `fleet`). The names in brackets are tables, and each is a CSV file in `Datasets`. Whatever you write, keep
the result short, and return an error in words when nothing fits.

My function is called ____________________, and it tells the traveler ________________________________.

## 6. Add one more rule to the check

The check looks at the options, and it searches the reply for a false promise. But nothing makes sure that the reply names the flights
it proposes. This rule does. In `check()`, put it right above `return problems`:

```python
    for o in proposal["options"]:
        for flight in o["flights"]:
            if flight not in proposal["reply"]:
                problems.append(f"the reply doesn't name {flight}")
```

Test it without a model. This takes the proposal from your first run, checks it, then swaps its reply for a vague one and checks again:

```bash
python -c "import json, sys; sys.path.insert(0, 'notebooks'); from lesson_4_4_rebooking_flow import check; run = json.load(open('rebooking_run.json', encoding='utf-8')); p = run['proposal']; options = next(t['result']['options'] for t in run['trace'] if t['function'] == 'get_rebooking_options'); print(check(p, options)); p['reply'] = 'An advisor will confirm your new flight.'; print(check(p, options))"
```

With our run it prints:

```text
[]
["the reply doesn't name Nexa Air 305", "the reply doesn't name Nexa Air 297"]
```

A new rule needs both tests: a good proposal must pass, and a bad one must fail. A rule that stops good proposals sends every traveler to
an advisor.

Now write one of your own. For example, should the reply be allowed to promise money? Test it with the same command, and put a reply in
it that your rule must stop.

My rule: ________________________________________________________________

Then run the flow once more, with both of your additions in it. Did it pass the first time, or did it need its retry? The line that starts
with `checks:` tells you.

```bash
python notebooks/lesson_4_4_rebooking_flow.py --save rebooking_rule.json
```

> [!IMPORTANT]
> Lab 4.6 puts this flow behind a web address, and Module 5 uses `rebooking_tools.py` again. Leave both files in a state that runs. If you
> want the originals back, look at your changes with `git diff` first. This command throws them away: `git restore notebooks/rebooking_tools.py notebooks/lesson_4_4_rebooking_flow.py`.

## 7. Clean up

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
| 1 | `No module named`, `can't open file`, `No CSV files in`, `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`, a sign-in error, or `Connection error` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `NotFoundError` with code 404 | The script can't find the deployment. Check that it's called `gpt-5.4-mini`. If it's new, wait five minutes |
| 3 | `AuthenticationError` with code 401, or `PermissionDeniedError` with code 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 4 | `KeyError` with the name of your function | The model asked for it, and your code doesn't know it. See place 2 in section 5 |
| 5 | `BadRequestError` with code 400, and `Invalid schema for function` | The description of your function doesn't fit `strict`. See place 3 in section 5: every property in `required`, and `additionalProperties` set to `False` |
| 6 | `TypeError` with `is not JSON serializable` | Your function returns something JSON doesn't know, like a date. Turn it into text first, with `str()` |
| 7 | `SyntaxError` or `IndentationError` | Compare your code with the lab's, spaces included. The Markdown file in your fork is easier to copy from than the PDF |
| 8 | `FileNotFoundError` from `--check-demo` | It needs the saved run of section 2 |
| 9 | `StopIteration` from `--check-demo` or from the test in section 6 | That run never asked for the rebooking options. Run section 2 again |
| 10 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
