<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 7.1: The Winter Banner

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 7.1

Nexa Air's app needs a winter banner. Generate it at three qualities, make a second picture from a reference photo, and let a brand
check, the content credentials and the price decide what may ship. Pictures cost more than text: this lab costs about 28 cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [One prompt, three qualities](#2-one-prompt-three-qualities) | 7.1.4, 7.1.5 |
| 3 | [A picture from the reference](#3-a-picture-from-the-reference) | 7.1.6 |
| 4 | [Check each picture](#4-check-each-picture) | 7.1.7 |
| 5 | [Two reference images in one request](#5-two-reference-images-in-one-request) | 7.1.6 |
| 6 | [A transparent icon](#6-a-transparent-icon) | 7.1.5 |
| 7 | [A streamed banner](#7-a-streamed-banner) | 7.1.5 |
| 8 | [Clean up](#8-clean-up) | 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of sections 2, 3, 4, 6 and 7 on December 23, 2026, on a Mac, in a project of our own, once each. The numbers under "ours" come from
> those runs. We haven't run section 5, two reference images in one request, so we can't tell you what comes back. We tried the commands on
> a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The photos in `Datasets/media/`. `python generate_data.py` downloads them as its last step. Skipped it? Run
  `python generate_data.py --extras-only`.
- The script `notebooks/lesson_7_1_generate_images.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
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

Set up your lab in Azure. If an earlier lab is still there, go to the deployments. Setup can take 15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work.

You need two deployments: an image model that draws, and the mini that checks. The image model first:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-image-2.6-flare --model-name gpt-image-2.6-flare --model-version 2026-11-04 --model-format OpenAI --sku-name GlobalStandard --sku-capacity 2
```

A capacity of 2 means two pictures a minute. Now the mini, if it isn't there from an earlier lab:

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

**What it costs, before your first paid call.** These are the prices for East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026.
The script has them in `PRICE`:

| # | What you pay for | US dollars for a million tokens |
|---|---|---|
| 1 | Image tokens out: the picture you get | 30.00 |
| 2 | Image tokens in: a reference photo you send | 8.00 |
| 3 | Text tokens in: your prompt | 5.00 |
| 4 | The mini's brand check, in and out | 0.825 and 4.95 |

Every run of a command makes new pictures, and you pay again. The two deployments cost nothing while they're idle.

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of section 5, from
`Resources/Lab 7.1 - The Winter Banner.md` in your fork.

## 2. One prompt, three qualities

Open the brand guide, `Datasets/documents/engagement/brand-visual-policy.md`, and next to it `PROMPT` in the script. Which of the
guide's rules for pictures isn't in the prompt?

My answer: ________________________________________________________________

### By hand, in the portal

First make one picture yourself, for about three cents:

1. Open [ai.azure.com](https://ai.azure.com), and your project `nexa-air-lab`. You're on its home page. Two addresses stand there:
   **Project endpoint** and **Azure OpenAI endpoint**. The script calls the second one.
2. In the menu, click **Models**, then `gpt-image-2.6-flare`. An image model has a playground of its own: Microsoft calls it the images
   playground.
3. In the settings, ask for one picture, and choose the widest shape there is, because it's a banner.
4. Print the lesson's prompt, and copy it:

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_7_1_generate_images as lab; print(lab.PROMPT)"
   ```

5. Paste in the prompt, and send it. Is it a white aircraft at a snowy gate? Is there a word or a logo in the picture that you didn't ask
   for?
6. Near the top of the page, click the button that shows the code. Microsoft's page calls it **View code**. In the mini's playground, it's
   **Continue in code**. Find your deployment, your prompt and your settings in it.

### With the script

Now send the prompt at low, medium and high quality. It takes about three minutes, because the script waits half a minute after each picture:

```bash
python notebooks/lesson_7_1_generate_images.py quality --save quality.json
```

The pictures are in `notebooks/out/`: `gate-dawn-low.jpg`, `gate-dawn-medium.jpg` and `gate-dawn-high.jpg`. Open all three, and zoom in on the
people, the belt loader and the tail:

| # | Quality | Image tokens out, ours | Yours | Cents, ours | Yours | What I see when I zoom in |
|---|---|---|---|---|---|---|
| 1 | low | 504 | ______ | 1.6 | ______ | ________________________________ |
| 2 | medium | 924 | ______ | 2.8 | ______ | ________________________________ |
| 3 | high | 1,080 | ______ | 3.3 | ______ | ________________________________ |

Pick one, and say why. "It's the best one" isn't a reason, if nobody can see the difference on a phone:

I pick: ________________________________________________________________

## 3. A picture from the reference

The model has never seen a Nexa Air aircraft, only your words about it. So send it a photo. First look at the original,
`Datasets/media/images/reference/REF-04.jpg`, and then read `REFERENCE_PROMPT` in the script: it says what to keep, and what to change.

```bash
python notebooks/lesson_7_1_generate_images.py reference --save reference.json
```

The new picture is `notebooks/out/gate-dusk-from-ref04.jpg`. Put it next to the original and next to the banner you picked:

| # | What to compare | Original | My banner | From the reference |
|---|---|---|---|---|
| 1 | Where the copper sweep sits on the tail | ______________ | ______________ | ______________ |
| 2 | The shape of the tail and the nose | ______________ | ______________ | ______________ |

What did the photo do that the prompt alone couldn't?

My answer: ________________________________________________________________

## 4. Check each picture

**The brand check.** The mini reads the guide and looks at your four pictures and at the original:

```bash
python notebooks/lesson_7_1_generate_images.py check --save brand_check.json
```

It prints the model's own verdict, and its reason. But let your code decide, from the fields. This does it, and prints the model's verdict
beside it:

```bash
python -c "import json; [print(c['image'].replace(chr(92), '/').split('/')[-1].ljust(26), 'passes' if c['nexa_air_tail'] and not (c['other_airline_marks'] or c['text_in_image'] or c['recognizable_people'] or c['watermark']) else 'TO A PERSON', '| the model says on brand:', c['on_brand']) for c in json.load(open('brand_check.json', encoding='utf-8'))['checks']]"
```

All five of ours passed, and the model agreed each time. Yours don't? Open the picture, and read the reason in `brand_check.json`: who's
right, the model or you?

My answer: ________________________________________________________________

**The credentials and the price.** This prints, for each of your four pictures: the image tokens in, the tokens out, the cost in US dollars,
and `True` if the file carries content credentials:

```bash
python -c "import json; runs = json.load(open('quality.json', encoding='utf-8'))['runs'] + [json.load(open('reference.json', encoding='utf-8'))]; [print(r['file'].ljust(32), str(r['usage']['input_tokens_details']['image_tokens']).rjust(6), str(r['usage']['output_tokens']).rjust(6), r['usd'], r['content_credentials']) for r in runs]"
```

All four of ours said `True`. It means that the file holds a manifest, not that anybody checked its signature.

Now price the picture from the reference yourself, with the table of section 1. Its usage is in `reference.json`:

| # | Part | Tokens, ours | Yours | US dollars, yours |
|---|---|---|---|---|
| 1 | Image tokens out | 924 | ______ | __________ |
| 2 | Image tokens in | 1,296 | ______ | __________ |
| 3 | Text tokens in | 77 | ______ | __________ |
| 4 | All together | | | __________ |

Does your total match `usd` in the file? Ours is 3.8 cents.

## 5. Two reference images in one request

One photo for the aircraft, one for the place. The script sends one photo only, so this step gets a small file of its own. Save it as
`notebooks/my_two_references.py`:

```python
"""Lab 7.1: two reference images in one request, with the lesson script's client."""
import lesson_7_1_generate_images as lab

PHOTOS = [lab.MEDIA / "reference" / name for name in ("REF-04.jpg", "REF-05.jpg")]
PROMPT = ("Two photos: the first shows an aircraft, the second a boarding gate. "
          "Show the seating area of the second photo at dusk, with the aircraft of the "
          "first photo outside the window, in light snow. Keep the aircraft's look "
          "exactly: plain white fuselage, graphite gray tail, one copper sweep. "
          "No text, letters or numbers anywhere. No people.")

files = [open(photo, "rb") for photo in PHOTOS]
r = lab.client().images.edit(
    model=lab.IMAGE_DEPLOYMENT, image=files, prompt=PROMPT, size=lab.SIZE,
    quality="medium", n=1, output_format="jpeg", output_compression=90)
u = r.usage.model_dump()
print("in:", u["input_tokens_details"], "out:", u["output_tokens"])
print("US dollars:", lab.cost(u))
print(lab.save_image("gate-two-references.jpg", r.data[0].b64_json))
```

Look at both photos first. Which of the two aircraft should you see outside the window, and how will you tell? Then run it. We
expect about five cents:

```bash
python notebooks/my_two_references.py
```

| # | What to check in `notebooks/out/gate-two-references.jpg` | Yours |
|---|---|---|
| 1 | Is it the room of the second photo? | ________________________________ |
| 2 | Whose tail is outside the window? | ________________________________ |
| 3 | Image tokens in | ________________________________ |

Not what you asked for? Say in the prompt which photo gives what, and what must not come from the other one. Each try costs about the same
again. The brand check of section 4 finds the new picture by itself, if you run it once more.

## 6. A transparent icon

```bash
python notebooks/lesson_7_1_generate_images.py icon --save icon.json
```

Ours was `RGBA`, with 55% of its pixels fully transparent, and cost 2.5 cents. An icon has to work on every background, so put yours on
white and on Nexa Air's graphite. This makes no new picture and costs nothing:

```bash
python -c "from PIL import Image; im = Image.open('notebooks/out/icon-transparent.png').convert('RGBA'); [Image.alpha_composite(Image.new('RGBA', im.size, c), im).convert('RGB').save('notebooks/out/icon-on-' + n + '.png') for n, c in [('white', (255, 255, 255)), ('graphite', (46, 52, 64))]]"
```

Open `icon-on-white.png` and `icon-on-graphite.png` in `notebooks/out/`. Would you ship it for both? If not, what would you change in the
prompt?

My answer: ________________________________________________________________

## 7. A streamed banner

The medium banner once more, and this time two rough versions arrive before it:

```bash
python notebooks/lesson_7_1_generate_images.py stream --save stream.json
```

The script prints each event with its seconds. It saves only the finished picture, `stream-gate-dawn-medium.jpg`.

| # | Event | Seconds, ours | Yours |
|---|---|---|---|
| 1 | First rough picture | 20.2 | ______ |
| 2 | Second rough picture | 21.1 | ______ |
| 3 | The finished one, with its usage | 22.9 | ______ |

If your user sits in front of the screen, what did streaming buy them in your run?

My answer: ________________________________________________________________

## 8. Clean up

Keep `quality.json`, `reference.json` and the pictures in `notebooks/out/` on your computer: Lab 7.6 and Lesson 11.3's lab use them again.
Git leaves that folder out of your commits.

Are you doing Lab 7.2 today? Then keep the lab and both deployments: they cost nothing while they're idle. Clean up at the end of the last
lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, both deployments with it. Your files stay on
your computer:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | `FileNotFoundError` with `Datasets/media` in the path | The photos are missing. Run `python generate_data.py --extras-only` in the root of your fork |
| 3 | The image model's deployment fails with `InsufficientQuota` | The command under this table shows your quota for it. With 1 left, use `--sku-capacity 1`, and in the script `time.sleep(61)` for `time.sleep(31)`. With none, ask for more: [aka.ms/oai/stuquotarequest](https://aka.ms/oai/stuquotarequest) |
| 4 | A deployment fails, and the message mentions the model or its version | Microsoft may have replaced it. This model retires on November 4, 2027. Deploy the image model that your Foundry portal offers, and change `IMAGE_DEPLOYMENT` in the script. The prices in `PRICE` are then no longer right |
| 5 | `NotFoundError` with code 404 | Check that your deployments are called `gpt-image-2.6-flare` and `gpt-5.4-mini`. If one is new, wait five minutes |
| 6 | An error with code 401 or 403 | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 7 | `RateLimitError` with code 429 | Two pictures a minute is your limit, and refused calls count too. Wait a full minute, then run the command again |
| 8 | `BadRequestError` that names the content filter | The prompt or a photo was flagged, and you got no picture. Change the prompt, or run it once more |
| 9 | `BadRequestError` that names a parameter | The model doesn't take that setting. The last line says which one |
| 10 | `FileNotFoundError` with `quality.json` or `reference.json` | You ran a step without `--save`, or you aren't in the root of your fork |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

For row 3, this prints your quota for the image model in East US 2. It only reads:

```bash
az cognitiveservices usage list --location eastus2 --query "[?name.value=='OpenAI.GlobalStandard.gpt-image-2.6-flare'].{used:currentValue, limit:limit}" --output table
```

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
