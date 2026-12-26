<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 7.4: Words for Every Picture

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 7.4

Nexa Air's media library is full of pictures without a word. Write their captions and their alt text with a model, check them in code, and
ask the pictures some questions, one of which they can't answer. The whole lab costs about eleven cents of tokens.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Write both captions](#2-write-both-captions) | 7.4.3, 7.4.4 |
| 3 | [Caption ten photos in one request](#3-caption-ten-photos-in-one-request) | 7.4.5 |
| 4 | [Write the alt text](#4-write-the-alt-text) | 7.4.6 |
| 5 | [Add the name check](#5-add-the-name-check) | 7.4.6, 7.4.8 |
| 6 | [Ask two questions of your own](#6-ask-two-questions-of-your-own) | 7.4.7 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the script's four tasks on December 19, 2026, on a Mac, in a project of our own. The numbers under "ours" come from those runs. On
> December 26, we ran your changes, too. With the three of section 5, no alt text said the name, and all 40 passed. In section 6, with two
> questions of our own, 48 of 50 answers were as we had said. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4.
- The pictures in `Datasets/media/`, which `python generate_data.py` downloads as its last step (Lesson 1.5). No such folder? Run
  `python generate_data.py --extras-only`: it adds the pictures, clips and calls, 87 MB, and leaves your tables as they are.
- The script `notebooks/lesson_7_4_describe_images.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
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

What it costs: the mini takes $0.825 for a million tokens in and $4.95 for a million out, on Data Zone Standard in East US 2. We read
these prices on Azure's price list on December 23, 2026. Today's are on the
[pricing page for Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/).

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code, from `Resources/Lab 7.4 - Words for Every Picture.md` in
your fork.

## 2. Write both captions

### By hand, in the portal

Start with one photo, for under a cent:

1. On the home page of your project in the [Foundry portal](https://ai.azure.com), click **Models**, in the menu, then `gpt-5.4-mini`.
2. Clear the box **Instructions**. Under **Tools**, open the menu at the end of the row **Web search**, and click **Remove**. The script sends
   neither.
3. Click the paper clip in the message box, and attach `Datasets/media/images/scenes/SCN-001.jpg`.
4. Send the concise prompt:

   ```text
   Write a caption of at most 12 words for this photo for Nexa Air's media library.
   ```

5. Start a new chat with the small bubble at the top right of the chat. If web search is back, remove it again. Then attach the same photo, and
   send the detailed prompt. This prints it:

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_7_4_describe_images as lab; print(lab.DETAILED)"
   ```

6. Which one would you want in a search result? Which one in the picture's record?

### With the script

The first ten scenes get two captions each: a short one, with the picture at low detail, and a detailed one, at high detail. Both prompts are
in the script, in `CONCISE` and `DETAILED`. Read them first:

```bash
python notebooks/lesson_7_4_describe_images.py captions --save captions.json
```

It makes twenty calls, for about two cents. This gives you the numbers for the table:

```bash
python -c "import json; rows = json.load(open('captions.json', encoding='utf-8'))['captions']; [print(k.ljust(9), '| longest', max(len(r[k].split()) for r in rows), 'words | tokens in', rows[0][k + '_usage']['input_tokens'], '| Nexa Air in', sum('nexa air' in r[k].lower() for r in rows), 'of', len(rows)) for k in ('concise', 'detailed')]"
```

You can type into the fields of the PDF:

| # | Caption | Longest, ours | Yours | Tokens in for one picture, ours | Yours | Say "Nexa Air", ours | Yours |
|---|---|---|---|---|---|---|---|
| 1 | Short, low detail | 10 words | ______ | 220 | ______ | 6 of 10 | ______ |
| 2 | Detailed, high detail | 46 words | ______ | 1,308 | ______ | 0 of 10 | ______ |

The model writes new captions each time, so yours will differ from ours. Now open `captions.json` next to the pictures
`SCN-001.jpg` to `SCN-010.jpg` in `Datasets/media/images/scenes/`. Pick one picture. What does its detailed caption tell you that you'd
miss in the short one, and is that worth about six times the tokens in?

My answer: ________________________________________________________________

## 3. Caption ten photos in one request

Ten bag photos, first one call at a time, then all ten in one request, each with its image ID in front of it:

```bash
python notebooks/lesson_7_4_describe_images.py batch --save batch.json
```

| # | What to compare | Ten calls, ours | Yours | One call, ours | Yours |
|---|---|---|---|---|---|
| 1 | Tokens in | 3,550 | ________ | 3,223 | ________ |
| 2 | Captions back | 10 | ________ | 10 | ________ |

This prints both captions of each photo, the one from its own call first:

```bash
python -c "import json; b = json.load(open('batch.json', encoding='utf-8')); many = {c['image_id']: c['caption'] for c in b['batch']['captions']}; [print(s['image_id'], s['caption'], many.get(s['image_id'], 'MISSING'), sep=' | ') for s in b['single']]"
```

The command matches them by ID, not by their order. Look at two of the photos in `Datasets/media/images/bags/`. Which of their two captions
would you keep?

My answer: ________________________________________________________________

## 4. Write the alt text

All forty scenes now get an alt text and a longer description, one call for each picture. This is the longest run of the lab, and it
costs about three cents:

```bash
python notebooks/lesson_7_4_describe_images.py alt --save alt_text.json
```

The last line says how many alt texts passed the script's two rules: at most 125 characters, and no opening like "image of". All forty of ours
did. How many of yours? ________

Rules check what they can count. You check the rest: open `alt_text.json`, and read five of them next to their pictures. Would someone who
can't see the picture know what it shows?

| # | Picture | Fit to publish? | If not, why? |
|---|---|---|---|
| 1 | ____________ | ________ | ________________________________ |
| 2 | ____________ | ________ | ________________________________ |
| 3 | ____________ | ________ | ________________________________ |
| 4 | ____________ | ________ | ________________________________ |
| 5 | ____________ | ________ | ________________________________ |

## 5. Add the name check

No picture shows a readable name. So an alt text that says "Nexa Air" tells people something they couldn't see. This counts them in the
file you just saved, without a model:

```bash
python -c "import json; rows = json.load(open('alt_text.json', encoding='utf-8'))['alt']; hits = [r for r in rows if 'nexa air' in r['alt_text'].lower()]; print(len(hits), 'of', len(rows)); [print(r['image'], r['alt_text'], sep=' | ') for r in hits]"
```

Ours: 11 of 40. Yours: ________

Now put that check into the code, so that nobody has to remember it. Open the script, and find `def alt(oc)`. Three changes. First, in
`rows.append(...)`, add this line under the one with `"banned_start"`:

```python
                     "names_brand": "nexa air" in a.lower(),
```

Second, replace the two lines that start with `ok =` and `print(f"{ok}`:

```python
    ok = sum(r["within_limit"] and not r["banned_start"] and not r["names_brand"]
             for r in rows)
    print(f"{ok} of {len(rows)} alt texts pass all three rules")
```

Third, take the name out of the prompt, because a rule only finds the slip, and doesn't stop it. In `ALT_RULES`, change
`this photo on Nexa Air's website` to `this photo on an airline's website`. Save the script, and run it again, into a new file:

```bash
python notebooks/lesson_7_4_describe_images.py alt --save alt_text_2.json
```

| # | What to compare | First run, ours | Yours | With your changes, yours |
|---|---|---|---|---|
| 1 | Alt texts that say "Nexa Air" | 11 | ______ | ______ |
| 2 | Alt texts that pass all three rules | 29 | ______ | ______ |

For the first run, row 2 is the number from section 4 without the texts that say "Nexa Air". For the second run, the script counts for you.
Then read three of the new texts: did the prompt lose anything you'd want back?

My answer: ________________________________________________________________

## 6. Ask two questions of your own

### The trap, by hand

First ask a photo something it can't answer:

1. Open the mini's playground again, as in section 2, and start a new chat. Is **Web search** there under **Tools**? Then remove it, so the
   answer can only come from the picture.
2. Clear the box **Instructions**, and paste in what this prints:

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_7_4_describe_images as lab; print(lab.GROUNDED)"
   ```

3. Attach `SCN-007.jpg` from the same folder, and ask:

   ```text
   What flight number is shown on the aircraft or on a sign?
   ```

4. The answer should be "not visible", with its reason. Look at the photo yourself: is there a number?
5. Now empty the box **Instructions**, start a new chat, and ask again, with the same photo. What's different?

   My answer: ________________________________________________________________

### Your two, with the script

The script asks three questions about each of the first ten scenes, and the model can answer yes, no or not visible. Now add two of your own:

- one that the photos can answer with yes or no, like "Is there snow on the ground?"
- one that sounds just as normal, but that none of these photos can answer

My question 4: ________________________________________________________________

My question 5: ________________________________________________________________

Before the model sees question 4, look at the ten pictures, and answer it yourself. Then add this to the script, right under the list
`QUESTIONS`, with your two questions, and with `yes`, `no` or `not visible` in place of each question mark:

```python
QUESTIONS += ["Your question 4?", "Your question 5?"]
MINE = {"SCN-001": "?", "SCN-002": "?", "SCN-003": "?", "SCN-004": "?", "SCN-005": "?",
        "SCN-006": "?", "SCN-007": "?", "SCN-008": "?", "SCN-009": "?", "SCN-010": "?"}
```

And in `def truth(sid, question)`, add these two lines right above its last `return`:

```python
    if question == QUESTIONS[3]:
        return MINE[sid]
```

For question 5, the last `return` already gives the right answer: not visible. Save, and run. It costs about three cents:

```bash
python notebooks/lesson_7_4_describe_images.py ask --save vqa.json
```

With the first three questions alone, 30 of our 30 answers matched the picture. Yours, of 50: ________

This prints the answers to your own two questions, with the evidence the model gave:

```bash
python -c "import json; [print(r['image'], r['question'], r['answer'], 'right' if r['right'] else 'NOT AS YOU SAID', r['evidence'], sep=' | ') for i, r in enumerate(json.load(open('vqa.json', encoding='utf-8'))['answers']) if i % 5 > 2]"
```

Look at every answer that isn't as you said, and at its picture again. Who was right, you or the model? And what would your app do with a
"not visible"?

My answer: ________________________________________________________________

## 7. Clean up

Are you doing another lab of this module today? Then keep the lab and its mini, which costs nothing while it's idle. Clean up at the end
of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, and takes a few minutes. Your script and your
saved runs stay on your computer. Wait for the last line, `nothing left from the labs`:

```bash
python labs/lab_env.py cleanup
```

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `FileNotFoundError` with `Datasets/media` in the path | The pictures aren't there yet. Run `python generate_data.py --extras-only` |
| 3 | `NotFoundError` with code 404 | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 4 | An error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 5 | `RateLimitError` with code 429 | Your mini is at its limit, and nothing was saved. Wait a minute, then run the same command again |
| 6 | `BadRequestError` in the middle of a run | The service refused a request, and the run wasn't saved. The last line says why. If it names the content filter, run the command once more |
| 7 | `KeyError: 'names_brand'` | The line of the first change is missing, or you haven't saved the script. See section 5 |
| 8 | `KeyError` with the name of a scene, like `'SCN-004'` | That scene is missing in `MINE`. It needs all ten |
| 9 | `SyntaxError` or `IndentationError` after a change | A bracket, a comma or a space got lost. `git diff notebooks/lesson_7_4_describe_images.py` shows what you changed |
| 10 | The mini's deployment fails | See rows 1 to 3 of section 7 in Lab 2.2 |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
