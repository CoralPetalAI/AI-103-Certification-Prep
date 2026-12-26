<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 7.3: The Winter Reel

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 7.3

Cut and join clips on your own computer, and then follow a video job from the prompt to the price. You don't need a video model for this lab:
from section 3 on, every step has a way without one, and that way costs nothing. With a model, the three clips cost about $2.34.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5 |
| 2 | [Cut and join two clips](#2-cut-and-join-two-clips) | 7.3.7 |
| 3 | [Choose your way](#3-choose-your-way) | 7.3.3, 7.3.6 |
| 4 | [A clip from text](#4-a-clip-from-text) | 7.3.4 |
| 5 | [A clip from a picture](#5-a-clip-from-a-picture) | 7.3.5 |
| 6 | [A clip from a last frame](#6-a-clip-from-a-last-frame) | 7.3.7 |
| 7 | [Price each clip](#7-price-each-clip) | 7.3.6 |
| 8 | [Clean up](#8-clean-up) | 1.4.8 |
| 9 | [If something goes wrong](#9-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran section 2 and every step "without a video model" in December 2026, on a Mac. We also sent two jobs to the model, one each:
> the text prompt of section 4 on December 23, 2026, and the picture of section 5 on December 26. What we call "ours" comes from those jobs. We
> haven't sent the last frame of section 6, so we can't tell you what comes back there. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The clips in `Datasets/media/`. `python generate_data.py` downloads them as its last step. Skipped it? Run
  `python generate_data.py --extras-only`.
- The script `notebooks/lesson_7_3_make_video.py`. Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then
  **Update branch**, and run `git pull`.
- ffmpeg, a free program that cuts and joins video. Install it once (the Linux command is for Ubuntu and Debian):

**Windows**

```powershell
winget install --exact --id Gyan.FFmpeg
```

**Mac**

```bash
brew install ffmpeg
```

**Linux**

```bash
sudo apt install ffmpeg
```

Then open a **new** terminal in the root of your fork, so that it finds ffmpeg, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

Both of these must print a version:

```bash
ffmpeg -version
ffprobe -version
```

Every command in this lab is one line. If you're reading the PDF, copy the long ones, and the code of sections 2 and 4, from
`Resources/Lab 7.3 - The Winter Reel.md` in your fork.

## 2. Cut and join two clips

This runs on your computer: no Azure and no cost. The script takes the first four seconds of `CLIP-1` and an eight-second shot of `CLIP-4`, joins
them, and then plays that shot again at double speed:

```bash
python notebooks/lesson_7_3_make_video.py cut --save cut.json
```

Watch `winter-reel.mp4` and `clip4-fast.mp4` in `notebooks/out/`. The clips in `Datasets/media/clips/` have 25 frames a second. How many does your reel
have, and why does a join need one number for both?

My answer: ________________________________________________________________

Now a reel of your own. Each of the six clips has three shots of the same length. Pick two clips, and change the names and the seconds. Save this as
`notebooks/my_reel.py`:

```python
"""Lab 7.3: a reel of your own, from two clips of the media pack."""
import lesson_7_3_make_video as lab

clips, out = lab.MEDIA / "clips", lab.OUT
lab.trim(clips / "CLIP-2.mp4", 2, 7, out / "my-first.mp4")    # from second 2 to 7
lab.trim(clips / "CLIP-5.mp4", 38, 44, out / "my-second.mp4")
lab.concat([out / "my-first.mp4", out / "my-second.mp4"], out / "my-reel.mp4")
print(lab.probe(out / "my-reel.mp4"))
```

```bash
python notebooks/my_reel.py
```

| # | My reel | Before the run, my guess | From `probe` |
|---|---|---|---|
| 1 | Its length in seconds | ______________ | ______________ |
| 2 | Frames a second | ______________ | ______________ |

## 3. Choose your way

Sections 4 to 7 follow three jobs: a clip from text, one from a picture, and one from a last frame. Pick your column:

| # | Section | Without a video model, $0 | With a video model, about $2.34 |
|---|---|---|---|
| 1 | 4 | The script's own job loop, with a pretend model | One job from the text prompt |
| 2 | 5 | The first frame, and your prompt for it | The same, and one job |
| 3 | 6 | The last frame, and your prompt for it | The same, and one job |
| 4 | 7 | The price of our clip, and of your plan | The price of your three clips |

**Without a video model:** go to section 4. You need no Azure for the rest of this lab.

**With a video model:** read this first.

- **Whose model it is.** The model is LTX v2.5 Fast, from fal, in public preview. It runs outside Microsoft's facilities, under
  [fal's terms](https://fal.ai/legal), and Microsoft's data protection terms don't apply. Read them on
  [Microsoft's page](https://learn.microsoft.com/azure/foundry/how-to/fal-ai-models/enable-fal-models), and decide if you agree. Is it your company's
  subscription? Then ask who's allowed to agree for it.
- **What you send.** Only what you'd hand to another company. The lab's prompts are made up, and its two pictures come from our own clips, made from
  AI-generated stills.
- **What it costs.** LTX v2.5 Fast costs $0.13 for each second at 1080p, so one six-second clip is $0.78, and three are $2.34. At 720p it's $0.09 a
  second: $0.54 and $1.62. For 720p, change `RESOLUTION` to `"720p"` and `PRICE_PER_SECOND` to `0.09` in the script. These are the prices for East US 2
  in Azure's public price list ([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)),
  read on December 23, 2026.
- **Who can use it.** Microsoft's page gives the free tier 0 requests a minute for these models. An owner or a contributor of the subscription has to
  switch the preview on, and that can take 30 minutes.

Set up your lab in Azure, if it isn't there from an earlier lab:

```bash
az login
python labs/lab_env.py setup
```

Two steps are left: switch the preview on, and deploy the model. Click through both portals, as in the lesson, or run the commands. Both ways change
your subscription, and with the deployment you accept fal's terms for your organization. So take them only if you agree.

### In the portals

1. Open [portal.azure.com](https://portal.azure.com). In the search box at the top, type `subscriptions`, and open **Subscriptions**.
2. Click your subscription. In its menu, open **Settings**, then **Preview features**.
3. Find `Fal.EnableDeploy`, which the page may also call "fal on Foundry", and open it. Read the terms in its description. If you agree, click
   **Register**, then **OK**. If not, click **Close**, and take the way without a video model.
4. Refresh the page now and then, until the feature's state is **Registered**. That can take up to 30 minutes.
5. Open [ai.azure.com](https://ai.azure.com), and your project `nexa-air-lab`. Click **Catalog**, then the tab **Models**. Search for `fal`, and
   open `Fal-LTX-2.5-Fast`.
6. Look at **Hosted on**: that's fal, not Azure. Read fal's terms before you click **Deploy**.
7. Click **Deploy**. If the portal offers you a choice, take **Custom settings**. Change the deployment name to `LTX-2.5-Fast`, because that's the
   name our script calls, choose **Global Standard**, and click **Deploy**. That can take up to 30 minutes, too.

### Or with commands

Switch the preview on, and ask for its state until it says `Registered`:

```bash
az feature register --namespace Microsoft.CognitiveServices --name Fal.EnableDeploy
az feature show --namespace Microsoft.CognitiveServices --name Fal.EnableDeploy --query properties.state --output tsv
```

Then pass it on, and deploy the model, with the `name` that setup printed. That can take up to 30 minutes, too:

```bash
az provider register -n Microsoft.CognitiveServices
az cognitiveservices account deployment create -g rg-ai103-lab -n <name> --deployment-name LTX-2.5-Fast --model-name Fal-LTX-2.5-Fast --model-version 2026-11-02 --model-format fal.ai --sku-name GlobalStandard --sku-capacity 1
```

### Then the endpoint variable

Set it in this terminal window, with the `projectEndpoint` from setup:

**Windows**

```powershell
$env:FOUNDRY_PROJECT_ENDPOINT = "<projectEndpoint>"
```

**Mac and Linux**

```bash
export FOUNDRY_PROJECT_ENDPOINT="<projectEndpoint>"
```

A capacity of 1 means one request a minute, so leave a minute between two jobs. Each command sends one job, and you pay for each job.

## 4. A clip from text

Read `TEXT_PROMPT` in the script, like a shot list. Find each part in it:

| # | Part | Its words in the prompt |
|---|---|---|
| 1 | The framing | ________________________________ |
| 2 | What the subject does | ________________________________ |
| 3 | The light | ________________________________ |
| 4 | How the camera moves | ________________________________ |
| 5 | What must not appear | ________________________________ |

**Without a video model.** Run the script's real job loop, `collect()`, with a pretend model that answers the way a service does. Your winter reel from
section 2 plays the finished clip. Save this as `notebooks/my_pretend_job.py`:

```python
"""Lab 7.3: the script's own job loop with a pretend model. No Azure, no cost."""
import time

import lesson_7_3_make_video as lab

ANSWERS = iter(["IN_PROGRESS", "IN_PROGRESS", "COMPLETED"])   # one for each poll
REEL = lab.OUT / "winter-reel.mp4"


def pretend_read(url):
    print("  asked:", url)
    if url.endswith("/status"):
        return {"status": next(ANSWERS)}
    return {"video": {"url": "https://pretend/clip.mp4"}}


lab.base_url = lambda: "https://pretend"
lab.get_json = pretend_read
lab.download = lambda url: REEL.read_bytes()
run = lab.collect("job-1", "text-to-video/fast", lab.SETTINGS, "pretend-clip", time.time())
keys = ("statuses", "polls", "waited_seconds", "seconds", "file")
print({key: run.get(key) for key in keys})
```

```bash
python notebooks/my_pretend_job.py
```

Now make the job fail: change the last answer to `"FAILED"`, and run it again. What's in `file` this time, and what should your app tell the person
who's waiting?

My answer: ________________________________________________________________

**With a video model.** One job, $0.78. Submit it, and look at the clock:

```bash
python notebooks/lesson_7_3_make_video.py text --save text.json
```

Then watch `notebooks/out/text-clip.mp4` to the end, twice. Compare it with the prompt, part by part. In ours, the suitcases came down the belt, and we'd
asked for up.

**Both ways.** Here's our job. Next to it, write your own, or your pretend one:

| # | From the saved run | Ours | Yours |
|---|---|---|---|
| 1 | Statuses, in order | IN_PROGRESS, COMPLETED | ________________________ |
| 2 | Polls, one every five seconds | 10 | ________________________ |
| 3 | Seconds until the clip was here | 62.7 | ________________________ |
| 4 | Length of the clip, in seconds | 6.0 | ________________________ |

What does your app do in all those seconds, if a person is waiting for the clip?

My answer: ________________________________________________________________

## 5. A clip from a picture

The picture becomes frame one, so the prompt says only what moves. This takes the first frame out of `CLIP-6`. It runs on your computer, for both ways:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_7_3_make_video as lab; lab.first_frame(lab.MEDIA / 'clips/CLIP-6.mp4', lab.OUT / 'first-frame.png')"
```

Open `notebooks/out/first-frame.png`. Before you read ours, write a prompt for it: what moves, what stays, and what the camera does. Is
it longer than the field? Then keep it in a text file.

My prompt: ________________________________________________________________

Now compare it with `IMAGE_PROMPT` in the script:

| # | What to check | Mine: yes or no |
|---|---|---|
| 1 | It says what moves, and doesn't describe the picture again | ________ |
| 2 | It says what must stay as it is | ________ |
| 3 | It says what the camera does | ________ |
| 4 | It says what must not appear | ________ |

**Without a video model.** Your prompt and your picture are the whole request. Write down the two things you'd check first in the clip that
comes back:

My answer: ________________________________________________________________

**With a video model.** One job, $0.78. The first command sends our prompt, and the second one yours. Pick one:

```bash
python notebooks/lesson_7_3_make_video.py image --save image.json
python notebooks/lesson_7_3_make_video.py image --picture notebooks/out/first-frame.png --prompt "<your prompt>" --save image.json
```

Watch `notebooks/out/picture-clip.mp4` to the end. Is its first frame your picture? Does anything move that shouldn't?

My answer: ________________________________________________________________

**Both ways.** This is what came back for us, from our prompt, at 720p:

| # | What we checked | Ours |
|---|---|---|
| 1 | The wait | 43 seconds, 6 polls |
| 2 | The clip | 6.0 seconds, 1280 x 720, $0.54 |
| 3 | Frame one | Our picture, with about 3 percent cut off at each edge |
| 4 | What we'd asked for | The camera held still, and snow fell and settled on the concrete |
| 5 | What we hadn't asked for | The belt didn't move, and the suitcase kept its place on the belt. The loader's long arm tilted up instead, until its end stood far above the floor of the hold |

Read `IMAGE_PROMPT` again: "starts to move up toward the open hold." What would you write, so that only the belt moves?

My answer: ________________________________________________________________

## 6. A clip from a last frame

To go on from a clip, start a new job with its last frame. This takes the last frame out of `CLIP-4`, on your computer, for both ways:

```bash
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_7_3_make_video as lab; lab.last_frame(lab.MEDIA / 'clips/CLIP-4.mp4', lab.OUT / 'last-frame.png')"
```

Play `Datasets/media/clips/CLIP-4.mp4` to the end, and hold it there. Is it the same picture as `notebooks/out/last-frame.png`? Then write what happens
next, in one or two sentences:

My prompt: ________________________________________________________________

**Without a video model.** Compare yours with `EXTEND_PROMPT` in the script. Which words of ours make sure that the second clip fits the first one?

My answer: ________________________________________________________________

**With a video model.** One job, $0.78. Again, pick our prompt or yours:

```bash
python notebooks/lesson_7_3_make_video.py extend --save extend.json
python notebooks/lesson_7_3_make_video.py extend --clip Datasets/media/clips/CLIP-4.mp4 --prompt "<your prompt>" --save extend.json
```

You get a second file, `notebooks/out/next-clip.mp4`. Play it right after `CLIP-4`. Can you see where one ends and the other begins?

My answer: ________________________________________________________________

**Keep the model's clips whole.** If a clip carries content credentials, the script takes no frame from it and doesn't cut it, because ffmpeg would write
a new file without them, and this model's license says to keep them. It also says to call the video AI-generated wherever you show it.
Before you publish one, read the terms on outputs.

## 7. Price each clip

You pay for each second of video that comes out. So take the real length, not the one you asked for: some models return a little more.

**Without a video model.** Price our clip, and then your plan for sections 5 and 6: six seconds is the shortest clip of this model. The prices are in
section 3:

| # | Clip | Seconds | Resolution | US dollars for a second | US dollars |
|---|---|---|---|---|---|
| 1 | Ours, from text | 6.0 | 1080p | 0.13 | ________ |
| 2 | Yours, from the picture | ________ | ________ | ________ | ________ |
| 3 | Yours, from the last frame | ________ | ________ | ________ | ________ |

**With a video model.** The script measured each clip with `ffprobe`. This prints the real lengths and what they cost:

```bash
python -c "import json; runs = [json.load(open(f, encoding='utf-8')) for f in ('text.json', 'image.json', 'extend.json')]; [print(r['file'].ljust(22), r['seconds'], 'seconds, US dollars:', r['usd']) for r in runs]; print('all together:', round(sum(r['usd'] for r in runs), 2))"
```

All together: ________________

**Both ways.** Nexa Air wants to try ten prompts before it picks one. What would you change in the settings for the tries?

My answer: ________________________________________________________________

## 8. Clean up

**Without a video model,** there's nothing in Azure to clean up. `notebooks/out/` can stay: Git leaves that folder out of your commits.

**With a video model,** copy the clips you want to keep. The deployment costs nothing while it's idle. But as long as it's there,
a script can send data to fal, so delete it when you're done, even if you go on with Lab 7.4:

```bash
az cognitiveservices account deployment delete -g rg-ai103-lab -n <name> --deployment-name LTX-2.5-Fast
```

You don't want fal's models in this subscription anymore? Then switch the preview off as well:

```bash
az feature unregister --namespace Microsoft.CognitiveServices --name Fal.EnableDeploy
```

Are you doing another lab of this module today? Then keep the rest of the lab. Otherwise delete the whole group `rg-ai103-lab`. Cleanup doesn't
ask first:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 9. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See rows 1 to 5 of section 8 in Lab 4.1. Without a video model, you don't need the variable: check that you ran `cut` or your own file, not `text`, `image` or `extend` |
| 2 | `FileNotFoundError` with `ffmpeg` or `ffprobe`, or on Windows `The system cannot find the file specified` | This terminal doesn't find ffmpeg. Install it (section 1), open a new terminal, and switch your environment on again |
| 3 | `FileNotFoundError` with `Datasets/media` in the path | The clips are missing. Run `python generate_data.py --extras-only` in the root of your fork |
| 4 | `FileNotFoundError` with `winter-reel.mp4`, or `Error opening output files` | Run `cut` of section 2 first. It makes the folder and the reel |
| 5 | `Unknown encoder 'libx264'` | Your ffmpeg is a small build. Install the one of section 1 |
| 6 | The preview stays at `Registering` | It can take 30 minutes. If you get an authorization error instead, an owner or a contributor of the subscription has to do it |
| 7 | The deployment fails | Check that the state is `Registered`, and run `az provider register` again. With `InsufficientQuota`, your subscription has no quota for this model: take the way without one |
| 8 | `HTTP 401`, `HTTP 403` or `HTTP 404` | No job was made, and you pay nothing. Your role or your deployment is still new: wait up to ten minutes. For 404, check the name `LTX-2.5-Fast` |
| 9 | `HTTP 429` | One request a minute is your limit. Wait a minute, then run it again |
| 10 | `HTTP 400` or `HTTP 422` for a picture | Our picture went through inside the request: a PNG of 1280 x 720, about 0.6 MB. If yours doesn't, make it smaller, or put it where the model can open it, such as a storage link that expires soon, and run `image` with that link after `--picture`, and with your `--prompt` |
| 11 | You closed the window, or the script stopped while it waited | Don't send the job again: it goes on, and you pay for it. The command under this table picks it up |
| 12 | `KeyError: 'file'` in section 7 | One of the jobs didn't finish. Look at `statuses` in its saved run |
| 13 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

For row 11, this waits for the job you've already sent, and saves its clip and its run. For another job, change `text-clip` to `picture-clip` or
`next-clip`, and `text.json` with it:

```bash
python -c "import json, sys, time; sys.path.insert(0, 'notebooks'); import lesson_7_3_make_video as lab; job = json.load(open('notebooks/out/text-clip.request.json')); run = lab.collect(job['request_id'], job['route'], lab.SETTINGS, 'text-clip', time.time()); json.dump(run, open('text.json', 'w'), indent=1); print(run['statuses'])"
```

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
