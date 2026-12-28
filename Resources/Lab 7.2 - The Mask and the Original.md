<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 7.2: The Mask and the Original

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 7.2

The brand team wants part of a photo changed, and everything else left as it was approved. Edit four photos, measure what really changed,
and paste the original back where nothing may move. Then draw a mask of your own. This lab costs about 29 cents.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 7.1 |
| 2 | [Run the four edits, and measure them](#2-run-the-four-edits-and-measure-them) | 7.2.4, 7.2.5 |
| 3 | [Composite the masked ones](#3-composite-the-masked-ones) | 7.2.4 |
| 4 | [The brand check, on edits and sources](#4-the-brand-check-on-edits-and-sources) | 7.2.7 |
| 5 | [Mask the ramp photo yourself, and add snow](#5-mask-the-ramp-photo-yourself-and-add-snow) | 7.2.3, 7.2.8 |
| 6 | [Redo the red tail at low quality](#6-redo-the-red-tail-at-low-quality) | 7.2.5, 7.2.6 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the commands of sections 2, 3, 4 and 6 on December 23, 2026, on a Mac, in a project of our own, once each, and the check of the originals in section
> 4 on December 19. The numbers under "ours" come from those runs. On December 26, we ran the commands once more, with section 5's snow
> edit: one edit, just under four cents. Compare its two pictures closely, the edit and the composite. We tried the commands on a Mac only, not
> on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The photos and masks in `Datasets/media/`. `python generate_data.py` downloads them as its last step. Skipped it? Run
  `python generate_data.py --extras-only`.
- The script `notebooks/lesson_7_2_edit_images.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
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

Set up your lab in Azure. If Lab 7.1 is still there with both deployments, go to the endpoint variable. Setup can take 15 minutes or more
when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Deploy the image model that edits, and the mini that checks:

```bash
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name gpt-image-2.6-flare --model-name gpt-image-2.6-flare --model-version 2026-11-04 --model-format OpenAI --sku-name GlobalStandard --sku-capacity 2
```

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

**What it costs, before your first paid call.** An edit at medium quality cost us 3.8 cents, and at low quality 2.6 cents. The photo you
send in is part of that. The prices are those of Lab 7.1, for East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026.
Every run of a command makes new pictures, and you pay again. Measuring, masks and composites run on your computer and cost nothing.

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of section 5, from
`Resources/Lab 7.2 - The Mask and the Original.md` in your fork.

## 2. Run the four edits, and measure them

Read `EDITS` in the script: four edits of three photos, two with a mask and two without. The photos are in
`Datasets/media/images/reference/`, the masks next to them in `masks/`. Which edit will change the most outside the area you'd want?

My guess: ________________________________________________________________

### By hand, in the portal

Try one of the four yourself, the one with the red tail. It costs about four cents:

1. On the home page of your project in the [Foundry portal](https://ai.azure.com), click **Models**, in the menu, then
   `gpt-image-2.6-flare`, as in Lab 7.1.
2. Attach `Datasets/media/images/reference/REF-04.jpg`, the aircraft in snow. In the settings, choose the widest shape there is, like the
   photo.
3. Send this prompt, without a mask:

   ```text
   Paint the aircraft's tail bright red. Keep everything else as it is. No text, no people.
   ```

4. Compare the result with the photo. What else changed? Write down your guess: the script will measure it.

   What else changed, my guess: ________________________________________________

The masks come with the script. Microsoft's page on the [playgrounds](https://learn.microsoft.com/azure/foundry/concepts/concept-playgrounds)
offers inpainting there for gpt-image-1 and gpt-image-2, and doesn't name our model.

### With the script

Now run all four. It takes about four minutes, because the script waits half a minute after each picture:

```bash
python notebooks/lesson_7_2_edit_images.py edit --save edits.json
python notebooks/lesson_7_2_edit_images.py measure --save changes.json
```

The second command calls no model. It compares every pixel with the original, and prints shares: 0.25 is a quarter of the pixels.

| # | Edit | Changed inside the box, ours | Yours | Outside it, ours | Yours |
|---|---|---|---|---|---|
| 1 | `ref01-snow-masked` | 0.71 | ________ | 0.21 | ________ |
| 2 | `ref01-snow-prompt-only`, measured with the same box | 0.70 | ________ | 0.19 | ________ |
| 3 | `ref03-cart-masked` | 0.50 | ________ | 0.04 | ________ |

The red tail has no box, so its line gives one share for the whole photo. Ours was 0.02. Yours: ________

**Now look inside the box.** A share can't tell you that something in there got lost. This cuts the tail out of the original, out of the
edit with the mask and out of the one without, and puts the three side by side:

```bash
python -c "from PIL import Image; names = ['Datasets/media/images/reference/REF-01.jpg', 'notebooks/out/ref01-snow-masked.jpg', 'notebooks/out/ref01-snow-prompt-only.jpg']; strip = Image.new('RGB', (800, 240), 'white'); [strip.paste(Image.open(n).convert('RGB').crop((300, 180, 560, 420)), (270 * i, 0)) for i, n in enumerate(names)]; strip.save('notebooks/out/three-tails.png')"
```

Open `notebooks/out/three-tails.png`. The prompt said to keep the aircraft exactly. Did it stay?

My answer: ________________________________________________________________

## 3. Composite the masked ones

`measure` has already pasted the original back around both boxes. The two new files are in `notebooks/out/` and end with
`-composited.jpg`. This prints what changed outside the box, first in the edit and then in the composite, and whether each of the two still
carries content credentials:

```bash
python -c "import json; runs = {r['name']: r for r in json.load(open('edits.json', encoding='utf-8'))['runs']}; [print(m['name'].ljust(18), '| outside:', m['changed_outside'], m['composited_changed_outside'], '| credentials:', runs[m['name']]['content_credentials'], m['composited_content_credentials']) for m in json.load(open('changes.json', encoding='utf-8'))['measures'] if m['mask']]"
```

| # | Edit | Outside the box in the composite, ours | Yours | Credentials in the edit, yours | In the composite, yours |
|---|---|---|---|---|---|
| 1 | `ref01-snow-masked` | 0.0002 | ________ | ________ | ________ |
| 2 | `ref03-cart-masked` | 0.0 | ________ | ________ | ________ |

The paste itself copies the original's pixels exactly. The few that still differ come from saving the composite as a JPEG again. Where pixels
must stay identical, save it as a PNG.

Open both composites, and follow the edge of the box with your eyes. Which of the two would you show the brand team, and what do you tell
them about its credentials?

My answer: ________________________________________________________________

## 4. The brand check, on edits and sources

First the four edits, then the three photos they came from:

```bash
python notebooks/lesson_7_2_edit_images.py check --save brand_check_edits.json
python notebooks/lesson_7_2_edit_images.py sources --save brand_check_sources.json
```

This prints all seven again, the sources first, with the fields that failed:

```bash
python -c "import json; [print(c['name'].ljust(24), 'on brand ' if c['on_brand'] else 'OFF BRAND', [k for k in ('other_airline_marks', 'text_in_image', 'recognizable_people', 'watermark') if c[k]] + ([] if c['nexa_air_tail'] else ['nexa_air_tail is false'])) for f in ('brand_check_sources.json', 'brand_check_edits.json') for c in json.load(open(f, encoding='utf-8'))['checks']]"
```

None of our four edits passed the first time, and two of four in a second run. Of the three sources, only `REF-04` passed, both times. For
each edit of yours that failed, find out who's to blame:

| # | Edit | Its source | What failed, yours | The edit, the source or the check? |
|---|---|---|---|---|
| 1 | `ref01-snow-masked` | `REF-01` | ____________________ | ____________________ |
| 2 | `ref01-snow-prompt-only` | `REF-01` | ____________________ | ____________________ |
| 3 | `ref03-cart-masked` | `REF-03` | ____________________ | ____________________ |
| 4 | `ref04-red-tail` | `REF-04` | ____________________ | ____________________ |

## 5. Mask the ramp photo yourself, and add snow

Open `Datasets/media/images/reference/REF-06.jpg`: an aircraft on the ramp, with a belt loader at its door. The brand team wants snow on the
ground, and the aircraft and the loader must stay as they are. The pack's own mask for this photo doesn't fit that, so draw yours. Save this as
`notebooks/my_ramp_snow.py`:

```python
"""Lab 7.2: snow on the ramp photo, with a mask of your own."""
import sys

import numpy as np
from PIL import Image

import lesson_7_2_edit_images as lab

# Fractions of the photo's size: (0, 0) is its upper left corner, (1, 1) its lower right.
BOX = (0, 0.67, 1, 1)    # left, top, right, bottom: here the model may edit
KEEP = []                # the corners of what must stay, though it's inside the box
PROMPT = ("Cover the concrete ground of the ramp with a thin layer of fresh snow. "
          "Change only the ground. Add no text, no vehicles and no people.")
EDIT = {"name": "ref06-snow", "image": "REF-06", "mask": "MY-MASK-06", "prompt": PROMPT}

photo = lab.MEDIA / "reference" / "REF-06.jpg"
mask = lab.MEDIA / "masks" / "MY-MASK-06.png"
lab.make_mask(photo, BOX, mask, keep=KEEP)
before = np.asarray(Image.open(photo).convert("RGB"))
inside = np.asarray(Image.open(mask))[:, :, 3] == 0
lab.OUT.mkdir(exist_ok=True)

if "send" not in sys.argv:    # free: your mask in coral, over the photo
    view = before.copy()
    view[inside] = view[inside] // 2 + np.array([127, 55, 48], dtype=np.uint8)
    Image.fromarray(view).save(lab.OUT / "my-mask-preview.png")
    print(f"{inside.mean():.0%} of the photo may change. Now look at my-mask-preview.png")
else:                         # one paid edit, then the measure and the composite
    lab.edit_all(lab.client(), [EDIT])
    after = Image.open(lab.OUT / "ref06-snow.jpg").convert("RGB")
    after = np.asarray(after.resize(before.shape[1::-1]))
    done = lab.composite(EDIT, before, after, inside)
    print("changed inside your mask:   ", lab.changed_share(before, after, inside))
    print("outside it, in the edit:    ", lab.changed_share(before, after, ~inside))
    print("outside it, in the composite:", lab.changed_share(before, done, ~inside))
```

**1. Draw the mask.** This sends nothing. It shows the photo, with the area that the model may edit in coral:

```bash
python notebooks/my_ramp_snow.py
```

Open `notebooks/out/my-mask-preview.png`. Wheels, a worker in a yellow vest, the loader and the bag carts are coral, too, so the model may
redraw them. Fill in `KEEP`: the corners of one area around all of them, in order, like the points of a drawing. The photo is 1,536 pixels wide and
864 high, so the point 384 pixels from the left and 570 from the top is the corner `(0.25, 0.66)`. You need at least three. Save, run the command again, and look again, until only bare ground is coral. Ours has seven corners.

My corners: ________________________________________________________________

**2. Send it.** One edit, about four cents:

```bash
python notebooks/my_ramp_snow.py send
```

The numbers come after half a minute more. The edit is `ref06-snow.jpg`, and the composite `ref06-snow-composited.jpg`, both in
`notebooks/out/`.

| # | What to check | Yours |
|---|---|---|
| 1 | Changed inside your mask | ________________________________ |
| 2 | Outside it, in the edit | ________________________________ |
| 3 | Outside it, in the composite | ________________________________ |
| 4 | Wheels, loader and carts next to the original | ________________________________ |
| 5 | The edge between snow and concrete in the composite | ________________________________ |

Which would you change first for a second try, the mask or the prompt?

My answer: ________________________________________________________________

## 6. Redo the red tail at low quality

The same photo and the same prompt as before, and only the quality is lower. The script sets it beside your medium one from `edits.json`:

```bash
python notebooks/lesson_7_2_edit_images.py low --save red_tail_low.json
```

| # | Quality | Changed outside the tail, ours | Yours | US dollars, ours | Yours |
|---|---|---|---|---|---|
| 1 | medium | 0.0027 | ________ | 0.038 | ________ |
| 2 | low | 0.0042 | ________ | 0.026 | ________ |

One run each, so a small gap can be chance. Open `ref04-red-tail.jpg` and `ref04-red-tail-low.jpg` in `notebooks/out/`, and compare the tail,
its copper sweep and the small details, too. Is the cheaper one good enough for a first draft?

My answer: ________________________________________________________________

## 7. Clean up

Keep the pictures in `notebooks/out/` on your computer: Lab 7.6 looks at their credentials again. Git leaves that folder out of your commits.

Are you doing another lab of this module today? Then keep the lab and both deployments: they cost nothing while they're idle. Clean up at the
end of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, both deployments with it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1 |
| 2 | An error from the image model: quota, version, code 401, 403, 404 or 429, or the content filter | See rows 3 to 8 of section 9 in Lab 7.1 |
| 3 | `FileNotFoundError` with `Datasets/media` in the path | The photos are missing. Run `python generate_data.py --extras-only` in the root of your fork |
| 4 | `FileNotFoundError` with `notebooks` and `out` in the path, or with `edits.json` | An edit is missing. Run section 2 first, with `--save edits.json`, and to the end |
| 5 | `BadRequestError` that names `input_fidelity` | You added a setting that not every image model takes. This one refuses it. Take it out: the prompt and the mask say what to keep |
| 6 | `TypeError: coordinate list must contain` or `TypeError: cannot unpack` from `my_ramp_snow.py` | `KEEP` needs at least three corners, each one a pair in its own parentheses |
| 7 | You fill in `KEEP`, and the preview stays the same | Write the corners as fractions from 0 to 1, not as pixels, and save the file |
| 8 | You fill in `KEEP`, and the preview shows only a thin line without coral | Two corners make a line, not an area. Add at least one more |
| 9 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
