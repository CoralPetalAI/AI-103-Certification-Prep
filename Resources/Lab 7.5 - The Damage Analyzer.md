<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 7.5: The Damage Analyzer

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 7.5

The Director of Baggage Services wants damage found in photos and in clips of the baggage hall. Build the analyzers, let them look at 120
bags and six clips, and find out where they're wrong. The whole lab costs about 70 cents, most of it for two runs over all the photos.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 4.1 |
| 2 | [Set the defaults, create the analyzers](#2-set-the-defaults-create-the-analyzers) | 7.5.3, 7.5.4 |
| 3 | [Try the prebuilt analyzer](#3-try-the-prebuilt-analyzer) | 7.5.3 |
| 4 | [Run the damage analyzer on every photo](#4-run-the-damage-analyzer-on-every-photo) | 7.5.4 |
| 5 | [Rewrite one description](#5-rewrite-one-description) | 7.5.4 |
| 6 | [Analyze the clips](#6-analyze-the-clips) | 7.5.5 |
| 7 | [Crop one clip to the loader](#7-crop-one-clip-to-the-loader) | 7.5.5 |
| 8 | [Delete the analyzers, clean up](#8-delete-the-analyzers-clean-up) | 7.5.8, 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the prebuilt analyzer on December 19, 2026, and the photos and clips on December 20, on a Mac, in a project of our own. The numbers
> under "ours" come from those runs. On December 26, we ran the photos twice more: 41 damaged with the old description, 43
> with the new one in section 5. We also cropped the clip in two ways, and the fall was found in one of them. On December 30, we made a
> project like the one in section 4, with a new storage account, one field and one photo. We tried the commands on a Mac only, not on Windows
> or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4.
- The photos and clips in `Datasets/media/`. `python generate_data.py` downloads them as its last step (Lesson 1.5). Skipped it? Run
  `python generate_data.py --extras-only`.
- The script `notebooks/lesson_7_5_cu_analyze.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
  **Update branch**, and run `git pull`.
- For section 7, the free program ffmpeg. `ffmpeg -version` tells you if you have it. If not, install it, and open a new terminal
  window: `winget install --exact --id Gyan.FFmpeg` on Windows, `brew install ffmpeg` on a Mac with Homebrew, `sudo apt install ffmpeg` on Ubuntu.
- About an hour and a half. Each run over all the photos took us nineteen minutes.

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
work. Deploy the mini, because your analyzers run on it:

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
for [Content Understanding](https://azure.microsoft.com/pricing/details/content-understanding/) and
[Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/):

| # | What | Price | In this lab |
|---|---|---|---|
| 1 | Contextualization, the service's own charge | $1 for a million tokens | 1,000 tokens a photo |
| 2 | Reading a video | $1 an hour | 4.5 minutes for all six clips |
| 3 | The mini on Data Zone Standard | $0.825 for a million tokens in, $4.95 out | about 600 tokens a photo |
| 4 | A storage account with one photo in it, section 4 | About 2 cents a month for a whole GB | Far less than a cent |

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of section 5, from
`Resources/Lab 7.5 - The Damage Analyzer.md` in your fork.

## 2. Set the defaults, create the analyzers

The first command tells your resource which deployment to use for the model names the analyzers ask for. You need it once per resource. The
second one creates three analyzers: one for photos, one for a single shot, and the parent that splits a clip into shots:

```bash
python notebooks/lesson_7_5_cu_analyze.py defaults
python notebooks/lesson_7_5_cu_analyze.py create
```

`defaults` prints the names and your deployment. `create` prints a line for each analyzer, with its status. Neither one analyzes anything, so
neither one costs anything.

Now read `PHOTO` in the script, above all the five descriptions. They're the instructions your model gets. If you were the model, which one
would you find unclear?

My answer: ________________________________________________________________

### Content Understanding Studio

In sections 3 and 4, you also try one photo by hand. For that, connect your resource to the Studio, once:

1. Open [contentunderstanding.ai.azure.com](https://contentunderstanding.ai.azure.com), and sign in with the account of your Azure
   subscription. The Studio is a website of its own. The playground in the Foundry portal runs on a preview version, and it can't make
   analyzers of your own.
2. Open the settings, and click **+ Add resource**. Choose your lab's resource, then **Next**.
3. There's a box, **Enable autodeployment for required models if no defaults are available**. Your `defaults` command has set the mini already,
   so leave the box empty at first, and click **Save**.
4. Does the Studio later ask for a model that you don't have, for example an embeddings model? Then come back here, and check that box: the
   Studio deploys what it needs to your resource. You pay for such a model only when it's used, and it goes with the lab's resource when you
   clean up.

On every page of a prebuilt analyzer, do two things first: switch **Auto run** off, and choose `2025-11-01 (General availability)` in the
list **Version**. The page starts with a preview version, and with Auto run on, it runs every file as soon as it's uploaded.

## 3. Try the prebuilt analyzer

First look for yourself. Open `BAG-001.jpg` to `BAG-010.jpg` in `Datasets/media/images/bags/`, and write down the bags you'd call damaged. Dirt
and scratches don't count:

Damaged, I say: ________________________________________________

### One bag by hand

Now one of them in the Studio, for under a cent:

1. On the Studio's home page, open the prebuilt analyzers, and choose image search, `prebuilt-imageSearch`. It describes a picture in words, so
   a search can find it. Click **Try it** on its card. Switch **Auto run** off, and choose the version `2025-11-01`.
2. Upload `BAG-004.jpg`, and click **Run analysis**. You get one paragraph.
3. Which question of the baggage team does it answer? Which one doesn't it?

   My answer: ________________________________________________________________

### Ten bags with the script

Then let `prebuilt-imageSearch` describe the same ten photos, for about two cents, and print its paragraphs in full:

```bash
python notebooks/lesson_7_5_cu_analyze.py prebuilt --save prebuilt.json
python -c "import json; [print(r['image'], r['summary'], '', sep='\n') for r in json.load(open('prebuilt.json', encoding='utf-8'))['photos']]"
```

| # | What to count | Ours | Yours |
|---|---|---|---|
| 1 | Damaged bags among the ten | 6 | ________ |
| 2 | Paragraphs that mention the damage | 4 | ________ |

What would your code have to do to get "damaged: yes" out of such a paragraph?

My answer: ________________________________________________________________

## 4. Run the damage analyzer on every photo

### The same fields in the Studio

First build it by hand, for one bag. Each run costs under a cent.

The Studio keeps a project's files in a storage account, Azure's place for files. Inside it, the files lie in containers, which are like
folders. Do you still have the storage account of Lab 4.6? Then take it, and skip this command. If not, make one now. Its name needs 3 to 24
small letters and digits, no hyphen, and nobody else in Azure may have it. So take your `<name>` without the hyphen, for example
`ai103lab1234abcd`. That's `<your-storage>` from here on. The command is the same on Windows, Mac and Linux. It took us half a minute, and it
may warn that TLS1_0 and TLS1_1 are retired. Yours asks for TLS1_2, so that's fine:

```bash
az storage account create -g rg-ai103-lab -n <your-storage> -l eastus2 --sku Standard_LRS --kind StorageV2 --min-tls-version TLS1_2 --allow-blob-public-access false --allow-shared-key-access false --tags program=AI-103 purpose=lab
```

Its keys are off, so only a role opens it. You don't have to give one: when you create the project, the Studio gives your lab's resource the
role **Storage Blob Data Contributor** on this account. With it, the resource can write your photo into the container, and read it again.

Now go to the Studio:

1. On the Studio's home page, click **Create a custom analyzer**. The form **Create a new project** opens. Give the project a name, for example
   `bag-by-hand`, and leave **Extract content and field with custom schema** chosen.
2. Further down, open **Advanced settings** if it's closed. The Studio has already filled it in, maybe with another storage account of yours.
   Choose the resource group `rg-ai103-lab`, then your storage account. Click **Create a new container**, type `bag-by-hand`, and click **OK**.
   Under **Chat completion model**, choose `gpt-5.4-mini`.
3. Read your choices once more, and click **Create**. You see **Creating project...** for about two minutes, because the new role needs time to
   work. Does it stop with an error? Wait a few minutes, and click **Create** again.
4. Upload `BAG-004.jpg` again, choose the template **Image Analysis**, and click **Save**. It's empty, and that's fine. Click **Add new field**
   for each of the five fields of `PHOTO`, with the names, types, methods and descriptions of the script. For the method **Classify**, click the
   tag beside it, and type the choices. In the Studio, write the choices with underscores: letters, digits and underscores only, for example
   `garment_bag`. Then click **Save**.
5. Click **Run analysis**. Now you get five answers instead of a paragraph. Check them against the photo.
6. Change one description, and run it again. What changes?

   My answer: ________________________________________________________________

7. Delete the project when you're done. Its container stays in your storage account, with the photo in it. That's fine: it costs next to
   nothing, and it goes with everything else when you clean up.

### All the photos with the script

Now your own analyzer, with its five fields, on all 120 photos. It costs about 20 cents, and it took us nineteen minutes. While it runs, watch
the six clips for section 6:

```bash
python notebooks/lesson_7_5_cu_analyze.py photos --save photos.json
```

> [!IMPORTANT]
> Project 3 needs all of them: it reads `photos.json` in the root of your fork, with all 120 photos. Don't stop the run early, and leave the
> file as it is.

This counts your answers:

```bash
python -c "import collections, json; P = json.load(open('photos.json', encoding='utf-8'))['photos']; print(sum(r['status'] == 'Succeeded' for r in P), 'photos analyzed,', sum(r.get('Damaged') is True for r in P), 'damaged,', dict(collections.Counter(r.get('DamageType') for r in P)))"
```

| # | What to count | Ours | Yours |
|---|---|---|---|
| 1 | Photos analyzed | 120 | ________ |
| 2 | Damaged | 40 | ________ |
| 3 | Of these: torn, broken wheel or handle, crushed | 18, 14, 8 | ________ |

The model reads the photos anew in every run, so your numbers can differ from ours. Counting isn't enough, though. Pick three photos that
came back as damaged, and check the part and the place against the picture:

| # | Photo | Part and place, says the analyzer | Is it right? |
|---|---|---|---|
| 1 | ____________ | ________________________________ | ____________ |
| 2 | ____________ | ________________________________ | ____________ |
| 3 | ____________ | ________________________________ | ____________ |

## 5. Rewrite one description

In our run, the damage it missed was nearly always a crushed soft bag. Read the description of `Damaged` again: "a crushed or dented
shell". A backpack has no shell. Write a description that counts crushed soft bags too, and still leaves out dirt and wear:

My description: ________________________________________________________________

Change only that one description. In the script, add this under the end of `PHOTO`, right above the line `SHOT_ANALYZER = ...`. Use this
wording, or write a better one:

```python
PHOTO["fieldSchema"]["fields"]["Damaged"]["description"] = (
    "True only if the photo shows visible damage to the bag: a tear, a broken or "
    "missing wheel or handle, a crushed or dented shell, or a soft bag that's "
    "crushed out of shape. Dirt or wear is not damage.")
```

Save the script. Your analyzer lives in Azure, so it still has the old description. Create it again, then run all the photos again, into a new
file. That's another 20 cents:

```bash
python notebooks/lesson_7_5_cu_analyze.py create
python notebooks/lesson_7_5_cu_analyze.py photos --save photos_2.json
```

This prints every photo that got another answer than the first time:

```bash
python -c "import json; A, B = [{r['image']: r for r in json.load(open(f, encoding='utf-8'))['photos']} for f in ('photos.json', 'photos_2.json')]; [print(i, A[i].get('Damaged'), '->', B[i].get('Damaged'), '|', B[i].get('BagType'), '|', B[i].get('DamageType'), '|', B[i].get('DamageRegion')) for i in A if A[i].get('Damaged') is not B[i].get('Damaged')]; print('damaged, first and second run:', *[sum(r.get('Damaged') is True for r in X.values()) for X in (A, B)])"
```

The labels behind the lesson's score, 40 of 46, aren't in your fork. You don't need them here: open every photo in that list, and decide
yourself who's right.

| # | What changed | How many | The new answer is right | The old one was right |
|---|---|---|---|---|
| 1 | From not damaged to damaged | ________ | ________ | ________ |
| 2 | From damaged to not damaged | ________ | ________ | ________ |

A description works on every photo, not only on the ones you had in mind. And a few answers can change by themselves, without your words. Would you
ship the new description?

My answer: ________________________________________________________________

## 6. Analyze the clips

Watch the six clips in `Datasets/media/clips/` first. In three of them, a bag tumbles to the ground. Which ones, and when?

| # | Clip | The fall starts at second | What falls, and from where |
|---|---|---|---|
| 1 | ____________ | ________ | ________________________________ |
| 2 | ____________ | ________ | ________________________________ |
| 3 | ____________ | ________ | ________________________________ |

Then let the video analyzer watch them. It costs about 22 cents, and it took us six minutes:

```bash
python notebooks/lesson_7_5_cu_analyze.py clips --save clips.json
```

This prints one line for each segment, with its times in seconds:

```bash
python -c "import json; [print(c['clip'], '|', g['start_ms'] / 1000, 'to', g['end_ms'] / 1000, '|', g['Setting'], '| falls:', g['BagFalls']) for c in json.load(open('clips.json', encoding='utf-8'))['clips'] for g in c.get('segments', [])]"
```

| # | What to count | Ours | Yours |
|---|---|---|---|
| 1 | Segments, in 18 shots | 18 | ________ |
| 2 | Falls found, of the 3 you saw | 0 | ________ |
| 3 | Falls reported where nothing falls | 0 | ________ |

Say what the baggage team can use these segments for, even when no fall was found:

My answer: ________________________________________________________________

## 7. Crop one clip to the loader

In `CLIP-3`, a bag falls off the belt loader, in a wide picture. Cut out the part around the loader, and see if the analyzer finds the fall now.
First save a still from second 12:

```bash
ffmpeg -ss 12 -i Datasets/media/clips/CLIP-3.mp4 -frames:v 1 -update 1 frame.png
```

Open `frame.png`. It's 1,280 pixels wide and 720 high. Choose a box around the loader: its width, its height, and how far its upper left corner
is from the left and from the top. For example, `640:360:0:0` is the upper left quarter of the picture. Leave some room below the loader,
because that's where the bag lands.

My box, width:height:left:top: ________________________

```bash
python notebooks/lesson_7_5_cu_analyze.py crop --box <width>:<height>:<left>:<top>
```

Watch `my_crop.mp4` before you pay for it. Can you see the whole fall? If not, choose another box, and crop again: that's free. Then
analyze it, for about three cents:

```bash
python notebooks/lesson_7_5_cu_analyze.py clips --clip my_crop.mp4 --save crop.json
```

For the lines per segment, run section 6's command again, with `crop.json` in place of `clips.json`.

| # | `CLIP-3` | Fall found, ours | Yours |
|---|---|---|---|
| 1 | The whole picture | no | ________ |
| 2 | Cropped to the loader | two boxes: one no, one yes | ________ |

One clip isn't a proof, whatever it says. What would you test next, before the baggage team relies on it?

My answer: ________________________________________________________________

## 8. Delete the analyzers, clean up

Your three analyzers stay in your resource until you delete them:

```bash
python notebooks/lesson_7_5_cu_analyze.py delete
```

It prints a line for each one: `204` means that it's gone. One that was never there gives `204`, too.

Are you doing Lab 7.6 today? Then keep the lab, its storage account and its mini. The mini costs nothing while it's idle, and the storage
account far less than a cent. Clean up at the end of the last lab you do.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, with your storage account and the files in it, and takes
a few minutes. Your script and your saved runs stay on your computer. Wait for the last line, `nothing left from the labs`:

```bash
python labs/lab_env.py cleanup
```

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 4 of section 8 in Lab 4.1 |
| 2 | `ConnectionError` with `Failed to resolve` or `Max retries exceeded` | The address is wrong, or you've cleaned up since. Copy `projectEndpoint` again from the end of setup |
| 3 | `FileNotFoundError` with `Datasets` in the path | The photos and clips aren't there yet. Run `python generate_data.py --extras-only` |
| 4 | `HTTPError: 401` or `HTTPError: 403` | Your role isn't active yet. Wait up to ten minutes after setup has given it to you |
| 5 | `HTTPError: 400` from `create`, or `HTTPError: 404` from `photos` or `clips` | Check that your deployment is called `gpt-5.4-mini`. Then run `defaults` and `create`, in this order |
| 6 | A run seems to hang | Your mini or the service is at its limit. The script waits, and tries the photo again, up to eight times |
| 7 | `FAILED` in the line of a photo or a clip | It didn't work after eight tries, and the run went on without it. Project 3 needs all 120 in `photos.json`, so run the command of section 4 again, and do it before section 5 changes the description |
| 8 | `throttled on every try` after `FAILED` | The service was busy eight times in a row. Wait a few minutes before you run the command again |
| 9 | The second run says the same as the first about everything | You didn't save the script, or you didn't run `create` after the change |
| 10 | `FileNotFoundError` from `crop`, or `ffmpeg` isn't found | ffmpeg isn't installed, or your terminal window is older than the installation. See section 1 |
| 11 | `CalledProcessError` from `crop` | The box is wider than 1,280 or higher than 720, or it isn't four numbers with colons |
| 12 | Setup, the mini's deployment or cleanup stops with an error | See section 8 of the Setup Guide, and rows 1 to 3 of section 7 in Lab 2.2 |
| 13 | The Studio's form says `No supported storage accounts found` | The resource group in the form has no storage account. Choose `rg-ai103-lab`. Still the same? Then create the account first, see section 4 |
| 14 | **Creating project...** ends with an error | The role that the Studio has given your lab's resource doesn't work yet. Wait a few minutes, and click **Create** again |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
