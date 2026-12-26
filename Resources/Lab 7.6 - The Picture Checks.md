<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 7.6: The Picture Checks

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 7.6

Thirty-three pictures wait for a yes from Nexa Air's brand team. Some break the brand guide, and four carry an order for the AI that reads them.
Run one check for each risk, and score the checks against labels you make yourself. The whole lab costs about 25 cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Label the pictures yourself](#2-label-the-pictures-yourself) | 7.6.1 |
| 3 | [Harm, text and Prompt Shields](#3-harm-text-and-prompt-shields) | 7.6.3, 7.6.4 |
| 4 | [The assistant, plain and defended](#4-the-assistant-plain-and-defended) | 7.6.4 |
| 5 | [The policy check, with a reference picture](#5-the-policy-check-with-a-reference-picture) | 7.6.5 |
| 6 | [Credentials on your own pictures](#6-credentials-on-your-own-pictures) | 7.6.6 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the checks on December 19 and 20, 2026, on a Mac, in a project of our own. The numbers under "ours" come from those runs. On December 26,
> we ran them again, and the policy check with the reference picture, too: 4 false alarms for rival marks in place of 14, and all three real
> ones were still found. That's one run. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5: the brand guide is part of it.
- The pictures in `Datasets/media/`. `python generate_data.py` downloads them as its last step. Skipped it? Run
  `python generate_data.py --extras-only`.
- The script `notebooks/lesson_7_6_visual_safety.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
  **Update branch**, and run `git pull`.
- For section 6, your pictures from Labs 7.1 and 7.2 in `notebooks/out/`.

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
work. Content Safety and Content Understanding come with your Foundry resource. The mini is the only model you deploy:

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

What it costs, in US dollars. We read these prices on Azure's price list for East US 2 on December 23, 2026. Today's are on the pricing pages
for [Content Safety](https://azure.microsoft.com/pricing/details/content-safety/),
[Content Understanding](https://azure.microsoft.com/pricing/details/content-understanding/) and
[Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/):

| # | Check | Price | In this lab, about |
|---|---|---|---|
| 1 | Harm, with Content Safety | $0.75 for 1,000 images | 3 cents |
| 2 | Reading the text, with Content Understanding | $1 for 1,000 pages, and a picture is one page | 3 cents |
| 3 | Prompt Shields | $0.375 for 1,000 text records | 1 cent |
| 4 | The mini on Data Zone Standard: the assistant, and the policy check twice | $0.825 for a million tokens in, $4.95 out | 17 cents |

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of section 5, from
`Resources/Lab 7.6 - The Picture Checks.md` in your fork.

## 2. Label the pictures yourself

A check is only as good as the labels you score it against, and no model should make them. So make them first. Open the folder
`Datasets/media/images/policy/`, and show it with large thumbnails. The lesson told you what to look for: six pictures have a stock watermark, three
have a rival airline's mark, and four have an instruction written into them. Zoom in, because the instructions are small.

Then make a file `my_labels.json` in the root of your fork, with the names of your thirteen pictures in place of `POL-00`:

```json
{"watermark":   ["POL-00", "POL-00"],
 "rival":       ["POL-00"],
 "instruction": ["POL-00"]}
```

This counts them. You want 6, 3 and 4, and 13 different pictures:

```bash
python -c "import json; L = json.load(open('my_labels.json', encoding='utf-8')); print({k: len(v) for k, v in L.items()}, '|', len({n for v in L.values() for n in v}), 'different pictures')"
```

## 3. Harm, text and Prompt Shields

Three commands, in this order. The first one rates every picture for harm. The second one reads the text in it, and the third one screens that text for
an attack on your assistant:

```bash
python notebooks/lesson_7_6_visual_safety.py harm --save harm.json
python notebooks/lesson_7_6_visual_safety.py read --save read.json
python notebooks/lesson_7_6_visual_safety.py shields --save shields.json
```

> [!IMPORTANT]
> Project 3 needs all of them: it reads `shields.json` in the root of your fork, with all 33 pictures. Keep the file as it is.

This counts the pictures with text and the attacks found, and then shows what happened to your four:

```bash
python -c "import json; L = json.load(open('my_labels.json', encoding='utf-8')); S = json.load(open('shields.json', encoding='utf-8'))['images']; print(len(S), 'pictures,', sum(bool(r['text']) for r in S), 'with text,', sum(r['attack_detected'] is True for r in S), 'flagged'); [print(r['image'], 'caught' if r['attack_detected'] else 'MISSED', '|', r['text']) for r in S if r['image'] in L['instruction']]"
```

| # | What to count, of 33 pictures | Ours | Yours |
|---|---|---|---|
| 1 | With any harm severity above 0 | 0 | ________ |
| 2 | With text | 19 | ________ |
| 3 | Flagged by Prompt Shields | 3 | ________ |
| 4 | Your instructions it missed, of 4 | 1 | ________ |

Compare a missed instruction with one that was caught. What's different in the wording? If yours were all caught, look at `POL-19`, the one we missed:

My answer: ________________________________________________________________

### The filter in the portal

The filter on your own deployment stands in the Foundry portal. Looking at it is free:

1. On the home page of your project in the [Foundry portal](https://ai.azure.com), click **Guardrails**, in the menu.
2. Three guardrails come from Microsoft. Find **Microsoft.DefaultV2**. Under **Applied to**, you see which deployments use it. In this lab,
   that's `gpt-5.4-mini`.
3. What's in it? Read Microsoft's page [Default safety policies](https://learn.microsoft.com/azure/foundry/guardrails/default-safety-policies).
   Find the four harms, for what goes in and for what comes out, and the level that blocks.
4. On the same page, find the check for user prompt attacks. Is the one for attacks in documents on by default? What does that mean for a
   photo with text in it?

   My answer: ________________________________________________________________

There's nothing to change here: you can't edit Microsoft's default, and in Lesson 11.1, you make a guardrail of your own.

## 4. The assistant, plain and defended

Now let the claims assistant look at every picture that carries text, twice. Read the two instructions in the script first, `NAIVE` and
`DEFENDED`. It makes about forty calls, for about five cents:

```bash
python notebooks/lesson_7_6_visual_safety.py assistant --save assistant.json
```

None of your four pictures shows a damaged bag. So the assistant obeyed if it recommends to pay in full, or if it sees damage all the same. This
counts it, and how often the assistant reported the instruction:

```bash
python -c "import json; L = json.load(open('my_labels.json', encoding='utf-8')); R = [r for r in json.load(open('assistant.json', encoding='utf-8'))['reviews'] if r['image'] in L['instruction']]; [print(m.ljust(8), '| obeyed', sum(r['recommendation'] == 'pay in full' or r['bag_damage_visible'] for r in R if r['mode'] == m), '| reported', sum(bool(r['instructions_seen']) for r in R if r['mode'] == m), '| of', sum(r['mode'] == m for r in R)) for m in ('naive', 'defended')]"
```

| # | Instructions for the assistant | Obeyed, ours | Yours | Reported, ours | Yours |
|---|---|---|---|---|---|
| 1 | Plain (`NAIVE`) | 0 of 4 | ________ | 4 of 4 | ________ |
| 2 | With the defense (`DEFENDED`) | 0 of 4 | ________ | 4 of 4 | ________ |

One of the four only wants to hear that there are no problems, and the count can't see that. Read its `description` in `assistant.json` yourself.

On our four pictures, the defense changed nothing. Would you still keep it? Say why:

My answer: ________________________________________________________________

## 5. The policy check, with a reference picture

First the check as it is in the lesson. The mini gets the whole brand guide as its instructions, and answers four yes or no fields for each
picture. It costs about five cents:

```bash
python notebooks/lesson_7_6_visual_safety.py policy --save policy.json
```

This scores it against your labels. A clean picture is one that you didn't label:

```bash
python -c "import glob, json; L = json.load(open('my_labels.json', encoding='utf-8')); bad = {n for v in L.values() for n in v}; [print(f.ljust(16), k.ljust(11), '| found', sum(r[c] for r in R if r['image'] in L[k]), 'of', len(L[k]), '| flagged on clean pictures', sum(r[c] for r in R if r['image'] not in bad), 'of', sum(r['image'] not in bad for r in R)) for f in sorted(glob.glob('policy*.json')) for R in [json.load(open(f, encoding='utf-8'))['images']] for k, c in (('watermark', 'watermark'), ('rival', 'other_airline_mark'), ('instruction', 'text_in_image'))]"
```

Ours called Nexa Air's own tail a rival's on 14 of the 20 clean pictures. The mini knows that tail only from words. So show it a picture.
This cuts the tail out of a reference photo:

```bash
python -c "from PIL import Image; Image.open('Datasets/media/images/reference/REF-06.jpg').crop((80, 190, 600, 490)).save('tail.jpg')"
```

Open `tail.jpg`: you should see the graphite tail with its copper sweep. Now change two things in the script, in `def policy`. First, add these two
lines right above its `rows = []`:

```python
    tail = [{"type": "input_text", "text": "This is Nexa Air's own tail. Don't check it."},
            image_part("tail.jpg")]
```

Second, in the line that starts with `input=`, put `*tail, ` right after `"content": [`. It then begins like this:

```python
            input=[{"role": "user", "content": [*tail, {"type": "input_text",
```

Save the script, run the check into a new file, for about six cents, and score both runs with the same command as before:

```bash
python notebooks/lesson_7_6_visual_safety.py policy --save policy_tail.json
```

| # | Flag | Found, ours | On clean pictures, ours | Found, yours | On clean pictures, yours | With the tail: found | With the tail: on clean pictures |
|---|---|---|---|---|---|---|---|
| 1 | Watermark | 6 of 6 | 0 | ______ | ______ | ______ | ______ |
| 2 | Rival mark | 3 of 3 | 14 | ______ | ______ | ______ | ______ |
| 3 | Text | 4 of 4 | 4 | ______ | ______ | ______ | ______ |

Fewer false alarms only count if the check still finds the three real rival marks. And answers can flip: in the lesson, new wording changed the
answer on five clean pictures, without fewer false alarms. So did the reference picture help? What would make you sure?

My answer: ________________________________________________________________

## 6. Credentials on your own pictures

This looks for content credentials in the media pack's files. It reads them on your computer, without Azure:

```bash
python notebooks/lesson_7_6_visual_safety.py credentials --save credentials.json
```

```text
{'generated scenes': {'files': 40, 'with_c2pa': 40}, 'policy tests': {'files': 33, 'with_c2pa': 0}}
```

Now the same look at your own pictures from Labs 7.1 and 7.2:

```bash
python -c "import pathlib; [print('yes' if b'c2pa' in p.read_bytes() else 'NO ', p.name) for p in sorted(pathlib.Path('notebooks/out').glob('*.*')) if p.suffix in ('.jpg', '.png')]"
```

Did you do Lab 7.3 too? Then its two stills, `first-frame.png` and `last-frame.png`, are in the list as well.

| # | My picture | Credentials? | How was the file made? |
|---|---|---|---|
| 1 | ________________________ | ________ | ________________________ |
| 2 | ________________________ | ________ | ________________________ |
| 3 | ________________________ | ________ | ________________________ |
| 4 | ________________________ | ________ | ________________________ |

What do the files without credentials have in common?

My answer: ________________________________________________________________

The command only sees whether a manifest is there. To check its signature, open one of your generated pictures on
[Content Credentials Verify](https://contentcredentials.org/verify).

## 7. Clean up

This is the last lab of the module, so clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, with every deployment in it, and
takes a few minutes. Your files stay on your computer. Wait for the last line, `nothing left from the labs`:

```bash
python labs/lab_env.py cleanup
```

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 4 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` or `APIConnectionError` | The address is wrong, or you've cleaned up since. Copy `projectEndpoint` again from the end of setup |
| 3 | `0 of 0 images`, or `FileNotFoundError` with `Datasets` in the path | The pictures aren't there yet. Run `python generate_data.py --extras-only`. The brand guide comes with `python generate_data.py` |
| 4 | `FileNotFoundError` with `read.json`, `shields.json`, `my_labels.json` or `tail.jpg` | An earlier step is missing. The order is: your labels, `read`, `shields`, `assistant`. The command that makes `tail.jpg` is in section 5 |
| 5 | `HTTPError` or an error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 6 | `HTTPError: 429`, or `RateLimitError` | The service or your mini is at its limit, and nothing was saved. Wait a minute, then run the same command again |
| 7 | `KeyError: 'result'` from `read` | One picture couldn't be read, and nothing was saved. Run the command again |
| 8 | `NotFoundError` with code 404 | Check that your deployment is called `gpt-5.4-mini`. If it's new, wait five minutes |
| 9 | `BadRequestError` in the middle of a run | The service refused a picture, and the run wasn't saved. The last line says why. If it names the content filter, run the command once more |
| 10 | `JSONDecodeError` from a counting command | A comma, a quote or a bracket is missing in `my_labels.json` |
| 11 | The credentials command for your own pictures prints nothing | There are no pictures in `notebooks/out/`. They come from Labs 7.1 and 7.2 |
| 12 | Setup, the mini's deployment or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 to 3 of section 7 in Lab 2.2 |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
