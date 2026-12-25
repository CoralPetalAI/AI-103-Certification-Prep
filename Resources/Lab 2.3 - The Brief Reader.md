<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 2.3: The Brief Reader

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 2.3

Read Nexa Air's four agent briefs with the script, make one agent's four choices yourself, and plan the search for the
maintenance documents. Then see in the Foundry portal where such choices are made. Sections 2 to 4 run on your computer. The
agent you make in section 5 costs nothing as long as you don't send it a message.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Run the brief reader](#2-run-the-brief-reader) | 2.3.8 |
| 3 | [Change one agent's four choices](#3-change-one-agents-four-choices) | 2.3.8 |
| 4 | [Plan the search for request 10](#4-plan-the-search-for-request-10) | 2.3.3, 2.3.4 |
| 5 | [See the choices in the Foundry portal](#5-see-the-choices-in-the-foundry-portal) | 2.3.6a, 2.3.8a |
| 6 | [Clean up](#6-clean-up) | 1.4.8 |
| 7 | [If something goes wrong](#7-if-something-goes-wrong) | Any time |

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The script `notebooks/lesson_2_3_agent_briefs.py`. If it isn't in your fork yet, open your fork on GitHub, click **Sync fork**, then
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

## 2. Run the brief reader

For each agent, the script prints the tools its brief asks for, what the brief says about memory, and our four choices:

```bash
python notebooks/lesson_2_3_agent_briefs.py
```

This is the smallest of the four agents:

```text
status agent (VP Operations Control Center): 2 tools: flight status (read only); translation
  memory in the brief: not stated
  retrieval  none: status comes from the flight status API
  memory     none
  tools      a read-only OpenAPI tool for flight status; Translator
  knowledge  none
```

The last two lines are about the data: how many messages name a flight number, and which file types the policy library
holds.

## 3. Change one agent's four choices

1. Pick one agent, and read its whole brief: `Datasets/documents/engagement/agent-brief-disruption.md`, or the one that
   ends in `baggage`, `policy` or `status`.
2. Open the script in VS Code, find your agent in `CHOICES`, and go through its four lines with these questions:

   | # | Choice | Ask yourself |
   |---|---|---|
   | 1 | `retrieval` | Does this agent search documents at all? Do people search with exact words, with their own words, or with both? |
   | 2 | `memory` | What must it still know after the conversation ends? Does the brief ask for that? |
   | 3 | `tools` | Which systems does it read, and where does it write? Do other agents need the same tools? |
   | 4 | `knowledge` | Which documents does it answer from, and which other agents use them? |

3. Write your own four choices, and say why on a new line above each one: `# why: <your reason in one line>`.
4. Save the file and run the script again. Your choices are now in the output.

Then test them against the last sentence of the brief, the one that starts with `Never`. If one of your tools could do what
it rules out, change the tool.

## 4. Plan the search for request 10

Request 10 in the catalog reads: "Search maintenance and ground-equipment documents, including scanned ones." It comes
from the VP Operations Control Center. The documents are in `Datasets/documents/maintenance`. Open a few of them, both
`.pdf` and `.png` files. Which ones hold text, and which ones are only a picture of a page? On a Mac, you may be able to
select words in a picture too. That's your Mac reading the picture: the file itself holds no text.

Then fill in your plan. You can type into the fields of the PDF:

| # | Decide | Your choice | Why, in a few words |
|---|---|---|---|
| 1 | Retrieval: keyword, vector or hybrid | ______________ | ________________________________________ |
| 2 | With the semantic ranker, or without | ______________ | ________________________________________ |
| 3 | Fields in the index: text, vector or both | ______________ | ________________________________________ |
| 4 | What a scanned page needs before it's indexed | ______________ | ________________________________________ |
| 5 | How often the indexer runs | ______________ | ________________________________________ |

Now try your plan on two searches: one with a document's exact number, like `MX-001`, and one in an engineer's own words. If
your plan would miss one of them, go back to row 1.

Keep your plan. You come back to these documents in Module 9.

## 5. See the choices in the Foundry portal

You need your lab in Azure for this section. If you cleaned up after Lab 2.2, set it up again. It takes a few minutes:

```bash
az login
python labs/lab_env.py setup
```

Setup also gives you the **Foundry User** role, and that can take up to ten minutes to work. If the portal says you don't
have permission, wait, and try again.

### Where the tools are

1. Open [ai.azure.com](https://ai.azure.com) and sign in with the account of your Azure subscription. If you see a switch
   called **New Foundry** at the top, turn it on.
2. At the top left, open the project `nexa-air-lab`. Now you're on its home page.
3. In the menu, click **Tools**. The first tab holds the **Toolboxes**.
4. Click the tab **Tools**, then **Connect a tool**. Scroll down to **File search**, **Code interpreter** and **Web search**.
   They're gray, because you switch them on inside an agent or a toolbox.
5. Click the tab **Custom**. Which of our four agents need one of these three entries, and which one? Check your answer with
   the output of section 2.
6. Click **Cancel**. You don't connect anything today.

My answer: ________________________________________________________________

### Where one agent's choices are

1. In the menu, click **Agents**, then **New agent**, then **Build an agent**.
2. Name it `flight-status-agent`, leave the mode on **Text**, and click **Create agent and open playground**. Give it up to a
   minute.
3. Look at **Model**. If you still have your deployment `gpt-5.4-mini` from Lab 2.2, pick it. If not, leave the model as it is.
   You won't send a message, so it doesn't matter today. If the portal asks for a model, deploy `gpt-5.4-mini` as in Lab
   2.2, section 2.
4. Go down to **Tools**. Web search is already there. The status agent doesn't need the public web, so take it
   out: point to its row, open the menu at its right end, and click **Remove**. The X in the note above it closes only the
   note.
5. Go on to **Knowledge** and **Memory**. The status agent needs neither, so leave both empty.
6. Click **Save**. At the top of the page, the agent now has version 2.

Now do the same in your head for the agent you picked in section 3. Which of your four choices would you make on this page, and
which one somewhere else?

My answer: ________________________________________________________________

## 6. Clean up

Delete your lab now, with your agent in it. Cleanup deletes the whole group `rg-ai103-lab` without asking:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 7. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named` and a name, or `command not found: python` | Your environment is off, or you're not in the root of your fork. See section 1 |
| 2 | `No such file or directory`, and a path that starts with `Datasets` | Run `python generate_data.py` in the root of your fork (Lesson 1.5) |
| 3 | `SyntaxError` or `KeyError` after your change | Every choice needs its quotes, and a comma at the end. Each `# why:` needs a line of its own |
| 4 | The portal opens a different project, or no project | Click the project's name at the top left, and pick `nexa-air-lab`. A new lab can take a few minutes to appear |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
