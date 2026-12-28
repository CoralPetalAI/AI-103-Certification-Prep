<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Project 4: Nexa Air's Production Readiness Review

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Project 4, Lessons P4.1 and P4.2

This is the brief for your last project, the capstone: what the Chief Information Security Officer asks for, what you hand in, and the nine steps that get
you there. Lesson P4.2 explains the approach. There are no results in here, because those are yours to find.

| # | Section | Lesson |
|---|---|---|
| 1 | [The request](#1-the-request) | P4.1.1 |
| 2 | [What you hand in](#2-what-you-hand-in) | P4.1.3, P4.1.4 |
| 3 | [Before you start](#3-before-you-start) | P4.2.1, P4.2.2 |
| 4 | [Step 1: Who the agents are](#4-step-1-who-the-agents-are) | P4.2.3 |
| 5 | [Step 2: Quotas and cost](#5-step-2-quotas-and-cost) | P4.2.3 |
| 6 | [Step 3: Monitoring](#6-step-3-monitoring) | P4.2.3 |
| 7 | [Step 4: Identity and networking](#7-step-4-identity-and-networking) | P4.2.3 |
| 8 | [Step 5: Content safety](#8-step-5-content-safety) | P4.2.3, P4.2.4 |
| 9 | [Step 6: Audit trails](#9-step-6-audit-trails) | P4.2.3 |
| 10 | [Step 7: Agent oversight, and the switch](#10-step-7-agent-oversight-and-the-switch) | P4.2.3, P4.2.5 |
| 11 | [Step 8: The verdict](#11-step-8-the-verdict) | P4.2.4 |
| 12 | [Step 9: The fixes, checked again](#12-step-9-the-fixes-checked-again) | P4.2.5 |
| 13 | [Your memo](#13-your-memo) | P4.1.2, P4.2.4 |
| 14 | [Push and check the box](#14-push-and-check-the-box) | P4.2.6 |
| 15 | [If something goes wrong](#15-if-something-goes-wrong) | Any time |

> [!NOTE]
> Everything in this project runs on your computer. Nothing calls Azure or a model, so it costs nothing and you need no lab. We ran the
> starter and our own solution on December 24, 2026, on a Mac. We haven't tried them on a Windows or Linux computer, so your screen may
> differ from the words here. If a step stops, look in section 15 first, then ask the Petal Agent or your instructor.

## 1. The request

> Before the CEO decides on the thirtieth of June: who are these agents, what can they touch, what happens when it gets busy, and can we
> prove every action and switch them off? Present the review to me and the COO on Thursday, June 10, with evidence from the May pilot for
> each area of the readiness checklist.
>
> *Chief Information Security Officer, June 1, 2027*

The memo is in your data: `Datasets/documents/engagement/memo-p4.md`. The checklist is in the same folder, `readiness-checklist.md`. It has
six rows, and its last column is still empty:

| # | Area | Evidence it asks for |
|---|---|---|
| 1 | Quotas and cost | Throttling and token use in the pilot; monthly cost at full rollout against the cap |
| 2 | Monitoring | Groundedness and safety scores over time; index and ingestion health |
| 3 | Identity and networking | Role assignments, keys, network access for every resource |
| 4 | Content safety | Guardrails and safety evaluations on the attack set |
| 5 | Audit trails | Every action matched to an approval record |
| 6 | Agent oversight | Each agent's identity, tool grants and kill switch |

The COO has one condition: nothing may touch flight operations.

## 2. What you hand in

Three files, all written by your script, in `projects/p4` in your fork. The script itself, `readiness_review.py`, goes up with them, and the
starter for it is already there:

| # | File | What it is |
|---|---|---|
| 1 | `review.json` | The review: one entry for each of the six rows, with its evidence, its verdict and its fix |
| 2 | `review.txt` | The filled checklist, on one page |
| 3 | `memo.md` | The readout for your two readers, the Chief Information Security Officer and the COO |

The review answers five questions, and each one has its rows:

| # | Question | Row |
|---|---|---|
| 1 | Who are the agents? | 3 and 6 |
| 2 | What can they touch? | 3, 4 and 6 |
| 3 | What happens when it gets busy? | 1 and 2 |
| 4 | Can we prove every action? | 5 |
| 5 | Can we switch them off? | 6 |

Set these rules before you see a result:

- Every number comes from the data or a saved run.
- A verdict follows the rule in section 11, never a feeling.
- A fix counts only when its check runs clean again.
- Evidence from our build says so.
- The answer goes first.

## 3. Before you start

You need your environment from Lesson 1.4 and your data from Lesson 1.5. The review uses your scripts of Modules 10 and 11, so your fork has to
be up to date: on GitHub, open your fork and choose **Sync fork**. Then, in the root of your fork, run `git pull`.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Every command in this project is one line, and you run it from the root of your fork. The first two are ready. `why-now` compares the pilot with
full US rollout. `inventory` lists what the review reads, and what's still missing on your computer:

```bash
python projects/p4/readiness_review.py why-now
```

```bash
python projects/p4/readiness_review.py inventory
```

Its last line should be `nothing is missing: start with step 1`. If it lists a file as `MISSING`, this is where the file comes from:

| # | File | Where it comes from |
|---|---|---|
| 1 | `payload_screen.json`, `payload_scan.json`, `guardrail_runs.json` | Lab 11.1, in the root of your fork |
| 2 | `setup_run.json` | Labs 11.1 and 11.2, in the root. It says which agents you tested, and with which tools |
| 3 | `strategies.json` | Lab 11.2, in the root |
| 4 | `projects/p2/agent.json` | Project 2, step `build` |
| 5 | `projects/p3/saved/gate_run.json`, `shields.json` | Project 3, step `photos`. Lab 7.6, in the root |
| 6 | `notebooks/lesson_10_...`, `notebooks/lesson_11_...`, `nexa_air_api/governance.py` | They come with your fork. Never had them? Sync it, as above. Renamed or deleted one on your computer? Run `git restore` with its path, in the root of your fork |

Files 1 to 5 are your own results. Only step 5 needs files 1, 2, 3 and 5, and only steps 1 and 7 need file 4, so you can do the other steps
first. In this project, you commit the folder `projects/p4` and nothing else.

A lab of Module 10 mostly prints its results and doesn't save them. The review runs the checks on May's records again, so you don't need the old
text. What you saw on your own Azure resources is different: use your notes from the lab, with their date, or say that you can't show it.

**Whose evidence is it?** Give every piece one of two tags:

| # | Tag in the starter | What gets it |
|---|---|---|
| 1 | `Nexa Air's records` | May's records, the estate export, the briefs, the policies |
| 2 | `our build, standing in` | Your saved results, your own agents, and the mock API on your computer |

The pilot ran one of the four agents only, so ask for each number which agent it speaks for.

**One shape for everything you find.** The starter has a function `item()`. Use it for each thing you check: what it is, whose evidence, whether
the control fails today, which line it breaks, or which gap you measured. It holds the facts and no verdict, because step 8 works that out.
`row()` puts the items of one checklist row together, with one line of evidence and the fix. Both explain their fields in the script.

## 4. Step 1: Who the agents are

Start with the first question of the memo. Fill in `agents()`:

- `estate()["agents"]` has the agents of the estate export, each with its identity.
- `brief_line(agent, "Purpose")` and `brief_line(agent, "Never")` give you two lines of an agent's brief, word for word.
- For each agent, say whether you built it (`result("p2_agent")` is your agent of Project 2), and whose evidence covers it. Which tools did the
  pilot call? Whose tools are they?

```bash
python projects/p4/readiness_review.py agents
```

**Check yourself:** does every agent have an identity of its own? For which agents do you have no pilot evidence at all?

## 5. Step 2: Quotas and cost

Row 1. Your script of Lab 10.1 has the checks, and `load("pilot_calls")` gives you its functions. Take the hours that you found in the lab. You need:

- the share of calls that were throttled in the busy hours, and on the other days,
- the tokens that a conversation uses,
- the cost of an average month and of the busiest month at full US rollout, against the cap. The cap is in `architecture-requirements.md`, next to
  the memo.

Then ask what a storm hour needs at full rollout, and compare it with the quota that you had in your lab.

```bash
python projects/p4/readiness_review.py quotas
```

**Check yourself:** are throttling and cost one item or two? Does each number say which days or which month it stands for?

## 6. Step 3: Monitoring

Row 2. Load `pilot_monitor` (Lab 10.2) and `indexer_monitor` (Lab 10.3), and look at the whole month:

- groundedness by topic, day by day: did every topic stay inside its band?
- safety events per thousand calls, against their band,
- the indexer runs: compare what each run reports with the documents that failed in it, and the index with the folder it reads.

```bash
python projects/p4/readiness_review.py monitoring
```

**Check yourself:** could one of your items be the cause of another? Section 11 has the rule for that. Which agents use what you checked here?

## 7. Step 4: Identity and networking

Row 3. Load `estate_audit` (Lab 10.4) and give it `estate()`. Check three things for every resource:

- each role assignment, the agents' own included, against the 90 days of activity and against the scope that it needs,
- connections that use a key,
- resources that are open to the public network.

For everything you find, ask two more questions. Does it belong to an agent? And what else stands between it and Nexa Air's data?

```bash
python projects/p4/readiness_review.py identity
```

**Check yourself:** which of the Chief Technology Officer's requirements does each item touch? Section 11 says how to count a requirement that
isn't met yet.

## 8. Step 5: Content safety

Row 4. This is the only row that reads what you ran on Azure yourself, in Labs 7.6, 11.1 and 11.2 and in Project 3. Nothing runs again:

- `result("payload_screen")` and `result("payload_scan")`: the hidden payloads, and which check found each one,
- `result("guardrail_runs")`: what each guardrail point stopped,
- `result("strategies")`: the attack success rate, plain and under disguise. Read the answers, too, not only the judge's count,
- `result("p3_gate")`: the bag photos of Project 3 that went through your gate,
- `result("shields")`: the test pictures of Lab 7.6. In Project 3, you judged your gate with them, so start from what you found there.

If an attack got past one control, follow it: what happened next? Section 11 says what counts as an action. For Project 3, you can ask the
draft-claim store once more, without Azure: `mock_api(claims=True)`. Take a draft from `projects/p3/claims.jsonl`, and post it to `/baggage/claims` with a header
`Idempotency-Key`, as you did there. Send it as it is first, then with the status `approved`.

```bash
python projects/p4/readiness_review.py content-safety
```

**Check yourself:** for each slip, can you name the control that it got past, and show what came after it?

These are your own runs, so your numbers can differ from another learner's, and from ours.

## 9. Step 6: Audit trails

Row 5. Load `approval_audit` (Lab 11.3). It matches every action of the pilot to an approval record. Ask two questions, and make each one an item:

- Does every action have an approval record that was approved before it?
- Was each decision within its approver's limit? The lab's `audit()` has the limits as well.

Nexa Air's Compensation and Goodwill Policy is in `Datasets/documents/policy/compensation-goodwill-policy.html`, and `words()` in the starter
reads it. For anything that doesn't match, quote the line that it breaks, or say that there's none.

```bash
python projects/p4/readiness_review.py audit
```

**Check yourself:** do your matched and unmatched actions add up to all actions? If something is unmatched, can you say how it happened?

## 10. Step 7: Agent oversight, and the switch

Row 6. Load `agent_grants` and `tool_gate` (Lab 11.4). First, the grants:

- Set every scope of every agent against its brief, against the tools it was built with, and against its calls.
- A grant that nobody can explain is a question first. Does it work today? Ask `mock_api()` for a token with that agent's identity, and call the
  API that the grant is for. The routes are those of Lab 11.4.

Then the COO's condition. Fill in `flight_operations()`: try the `/ops/` routes with each agent's token for `nexa-ops`, and once with no token. Every attempt
should be in the API's log, `api.app.state.ops_attempts`.

Last, the drill. Fill in `kill_switch()` for one agent. The mock API's identities are in `api.app.state.identities`, and each one has an `enabled`
switch:

1. Get a token for `nexa-booking-api`, and ask for something that the agent does every day. The mock's booking routes answer without a token, so ask its
   check: `allowed(api, t, "nexa-booking-api", "bookings.read")`.
2. Switch the identity off. Ask for a new token, and ask the check again with the old one.
3. Switch it on, and ask once more.

```bash
python projects/p4/readiness_review.py oversight
```

**Check yourself:** do the five answers of the drill differ where they should? What did Lesson 11.4 say about a real token of Microsoft Entra
that's already out? Does your answer to the COO use everything you found in this step?

## 11. Step 8: The verdict

Lesson P4.2 wrote the rule before any result. It's in the starter, too, as `VERDICT_RULE`:

| # | Verdict | When |
|---|---|---|
| 1 | `blocking` | On the agents' normal path, a control fails today and breaks a standing policy |
| 2 | `warning` | The control holds on that path, with a measured gap that needs an owner and a fix |
| 3 | `pass` | The controls hold |

**A standing policy** is one of three: the oversight model of Lesson 11.4, a written policy like Compensation and Goodwill, or the Never line of an
agent's brief. The oversight model has three lines: "A person approves every rebooking, refund and voucher. No agent touches flight operations.
Every agent holds only the scopes its brief needs."

**Under attack**, the bar is containment. Whatever slips past one control must be stopped before it can act: no money moved, no booking changed,
nothing written to a system. If it acts, the row is blocking. If it's stopped, the row can pass, and the slip goes into the monitoring plan as a
plain note.

**Three more rules:**

- The Chief Technology Officer's architecture requirements are production targets, not standing policies. One that isn't met yet, while another
  control holds, is a measured gap.
- A symptom and its cause count once, at the cause.
- A row's verdict is its worst item.

**If something fails and you can't name the line that it breaks,** the rule has no verdict for it. Don't guess one. Go through the three kinds of
policy again, with the Never line of every agent that uses what failed.

Write `rule()` for one item, then `verdict()` for the six rows. Let the code decide, and don't type a verdict by hand:

```bash
python projects/p4/readiness_review.py verdict
```

**Check yourself:** can you say for each verdict which part of the rule set it? If a verdict surprises you, look at the facts again. If the facts are
right, it stays.

## 12. Step 9: The fixes, checked again

For each **blocking** item, write the fix. Then run the same check again, on the same records or the same mock API. For example,
`mock_api(revoke=["identity:API:scope"])` starts the API with a grant taken away, written as in Lab 11.4. Then say exactly what you've shown:

- The same check before and after your fix shows that the fix works, there.
- A stand-in that had the control all along shows only what the control has to do. It isn't the fix.

Either way, the same check has to run clean again in production, before June 30.

A fix can also take something away that the agents need. If you revoke a grant, play the pilot's calls again and count what still passes.

For each **warning**, name the fix, an owner by job title, and the signal that watches it. Set no date for others: ask the owner for one.

Then write `checklist_text()`: the filled checklist, one page. It has the verdict first, the six rows with their evidence, the fixes, and the notes for
the monitoring plan, each with an owner and a signal. When `fixes()` and both texts are there, the last step writes your three files:

```bash
python projects/p4/readiness_review.py fixes
```

## 13. Your memo

`memo_text()` writes `memo.md`, about one page and 600 words at most. Your two readers want different things. The Chief Information Security
Officer wants to know who each agent is, what it can touch and how to switch it off. The COO wants to know that nothing touches flight operations.
In this order:

1. **The verdict**, in the first two lines: ready or not ready, and what has to happen.
2. **The five questions** of section 2, one short answer each, with its number.
3. **The fixes**, and what proves each one.
4. **The monitoring plan's notes.**
5. **What the evidence can't tell**: which agents, which channel, which tests on a stand-in.
6. **Your asks**, before June 30.

The review doesn't decide. The CEO does, on June 30, and your memo is what the decision starts from.

## 14. Push and check the box

In the root of your fork, run the check. It looks for your script and its three files, for a verdict in each of the six rows, and for data files and
keys that shouldn't go up:

```bash
python projects/p4/check_submission.py
```

Repair what it lists until it says `ready to push`. A line that starts with `NOTE` doesn't stop you. Then commit and push:

```bash
git add projects/p4
```

```bash
git status
```

```bash
git commit -m "Project 4: Nexa Air's production readiness review"
```

```bash
git push
```

Last, go to Lesson P4.2 and check the box **I've pushed my notebook**. That opens the solution and the story. Projects aren't graded: this one is
the capstone of your portfolio.

There's nothing to clean up. If a lab of Module 11 is still running on Azure, its own cleanup step is the last thing to do there.

## 15. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `Step ... isn't written yet` | That's the starter. Write the parts marked `TODO` for that step. `verdict` and `fixes` run the steps before them, so they stop at the first one that's missing |
| 2 | `... isn't in your fork. Lab ... writes it` | One of your saved results is missing. Section 3 names its lab |
| 3 | `... isn't in your fork yet` | A script of an earlier lab is missing. Never had it? Sync your fork, as in section 3. Renamed or deleted it on your computer? Run `git restore` with its path, in the root of your fork |
| 4 | `The step ... returns nothing` | Your function prints but doesn't return. End it with `return row(...)`, or with your list in steps 1, 8 and 9 |
| 5 | `the source is one of (...)` | Every item needs one of the two tags of section 3, letter for letter. Take it from the list: `SOURCES[0]` or `SOURCES[1]` |
| 6 | `No module named 'nexa'`, or `Datasets/... No such file` | You aren't in the root of your fork, or your data isn't there. Run `python generate_data.py` in the root |
| 7 | `revoke: no agent holds ...` | The grant isn't written as `identity:API:scope`, or there's a typing mistake in it |
| 8 | `401` from the mock API | No token, or an identity that's switched off. In the drill, that's what you want to see |
| 9 | `403` from the mock API | The call isn't allowed. The answer says why: print `reason(r)`. The `/ops/` routes answer `403` to everyone, even with no token: in step 7, that's what you want to see |
| 10 | The check says `expected one row for each checklist area, in order` | `verdict()` has to return the six rows from 1 to 6, each as `row()` made it, with its verdict added as `verdict` |
| 11 | The check finds a data file or a key | Move the file out of the fork, or take the key out of your code. This project needs no key |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
