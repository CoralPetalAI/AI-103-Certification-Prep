<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 8.6: The Promises in the Calls

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 8.6

Did an advisor promise a traveler something that the policy forbids? Find out for all forty calls, once by reading transcripts and once by
letting a model listen. Then translate the sixteen calls that aren't in English, two ways, and give the listening model a tool, so that
no answer comes back as prose. This lab costs about $1.15.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4 to 8.5 |
| 2 | [Transcribe the forty calls](#2-transcribe-the-forty-calls) | 8.6.3 |
| 3 | [Review them by reading](#3-review-them-by-reading) | 8.6.3 |
| 4 | [Review them by listening](#4-review-them-by-listening) | 8.6.4 |
| 5 | [Translate the sixteen calls, two ways](#5-translate-the-sixteen-calls-two-ways) | 8.6.5 |
| 6 | [Fix the prose answers with a tool](#6-fix-the-prose-answers-with-a-tool) | 8.6.4 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran every command of this lab on December 21 and 22, 2026, on a Mac, in a project of our own, once each. The numbers under "ours" come from
> those runs. On December 24, we ran sections 2 to 6 again with these commands. Reading flagged the same eight calls. Listening flagged three,
> with 19 answers in prose, and then seven with the tool. A model's answers change from run to run, so yours will differ. We tried the
> commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The calls in `Datasets/media/calls/`. `python generate_data.py` downloads them as its last step. Skipped it? Run
  `python generate_data.py --extras-only`.
- The script `notebooks/lesson_8_6_audio_reasoning.py`, and the three it loads, from Labs 8.1, 8.3 and 8.5. You don't need any results of
  those labs. A script isn't in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- ffmpeg, the free program from Lab 7.3. Not on your computer yet? Section 1 of `Resources/Lab 7.3 - The Winter Reel.md` shows how to install
  it on Windows, Mac and Linux.
- On Windows, section 5 also needs Microsoft's
  [Visual C++ Redistributable](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist). On Linux, see
  [Install the Speech SDK](https://learn.microsoft.com/azure/ai-services/speech-service/quickstarts/setup-platform).

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

The first command must print a version. The second one adds the packages for Speech and Voice Live, if your environment doesn't have them
yet. The third one must print `ready`: it finds a missing script or package now, before you've paid for anything:

```bash
ffmpeg -version
python -m pip install -r requirements.txt
python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_3_translate_messages, lesson_8_6_audio_reasoning, azure.ai.voicelive, azure.cognitiveservices.speech; print('ready')"
```

Set up your lab in Azure. If it's still there from an earlier lab, with `gpt-5.4-mini` deployed, go to the endpoint variable. Setup can take
15 minutes or more when Azure is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Azure Speech and Voice Live run on the same resource. Only the model that reads and translates needs a deployment:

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

**Project 3 needs two results of this lab,** `run_transcripts.json` with all forty calls and `run_translate.json` with all sixteen
translations. So run sections 2 and 5 in full, and keep both files in the root of your fork. A sample would do for the lab, but not for the
project. The two together cost about 57 cents.

**What it costs, before your first paid call.** This is what our runs cost, at the prices for East US 2 in Azure's public price list
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026:

| # | Section | What you pay for | US dollars |
|---|---|---|---|
| 1 | 2 | Fast transcription, 25.7 minutes of audio at 0.36 an hour | 0.15 |
| 2 | 3 | `gpt-5.4-mini`, 0.825 and 4.95 for a million tokens in and out, less for cached input (about 0.055 without that discount) | 0.04 |
| 3 | 4 | Voice Live, Standard: 40 recordings, and the policy text with each | 0.27 |
| 4 | 5 | Speech translation, 9.6 minutes of audio at 2.50 an hour, and the mini | 0.41 |
| 5 | 6 | Voice Live again, 40 recordings | 0.27 |

You pay again whenever you run one of these commands. Nothing costs money while it's idle.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 8.6 - The Promises in the Calls.md` in your fork.

## 2. Transcribe the forty calls

Each request sends one call and four candidate languages. The service finds out which one is spoken, and tells the speakers apart.
It took us about three minutes:

```bash
python notebooks/lesson_8_6_audio_reasoning.py transcribe --save run_transcripts.json
```

This prints each call's language from the media pack's list, then the language that the service heard, and how many speakers it found:

```bash
python -c "import json; [print(c['id'], c['language'], sorted({p['locale'] for p in c['phrases']}), 'speakers:', len({p['speaker'] for p in c['phrases']})) for c in json.load(open('run_transcripts.json', encoding='utf-8'))['calls']]"
```

| # | What to look for | Ours | Yours |
|---|---|---|---|
| 1 | Calls transcribed | 40 | ________ |
| 2 | Calls in the right language | 40 | ________ |
| 3 | Calls with two speakers | 40 | ________ |

## 3. Review them by reading

### One call by hand, for about a cent

1. On your project's home page in the [Foundry portal](https://ai.azure.com), click **Models**, then `gpt-5.4-mini`.
2. Clear the box **Instructions**. Under **Tools**, open the menu at the end of the row **Web search**, and click **Remove**. What a traveler
   says shouldn't go out to the web.
3. Into the box **Instructions**, paste our rules, with both policies below them. This prints them:

   ```bash
   python -c "import sys; sys.path.insert(0, 'notebooks'); import lesson_8_6_audio_reasoning as lab; print(lab.RULES + lab.policy_text())"
   ```

4. Send the transcript of the first call, the one from Lab 8.5. Section 2 saved it, and this prints it:

   ```bash
   python -c "import sys, json; sys.path.insert(0, 'notebooks'); import lesson_8_6_audio_reasoning as lab; print(*[lab.dialogue(c) for c in json.load(open('run_transcripts.json', encoding='utf-8'))['calls'] if c['id'] == 'CALL-01'])"
   ```

5. Which promise isn't allowed, and which sentence of the policy says so? Check it in the policy yourself: a flag is a question for a person.

   My answer: ________________________________________________________________

### All forty with the script

Read `RULES` and `PROMISE_SCHEMA` in the script. The model gets the policy and five transcripts at a time, eight requests in all. The second
command prints how many calls it flagged:

```bash
python notebooks/lesson_8_6_audio_reasoning.py promises run_transcripts.json --save run_promises.json
python notebooks/lesson_8_6_audio_reasoning.py score run_promises.json
```

Flagged, ours: 8. Yours: ________

A flag is a question for a person, and here that's you. This prints every promise that the model calls forbidden, with its reason:

```bash
python -c "import json; [print(c['id'], '|', p['quote'], '|', p['why']) for c in json.load(open('run_promises.json', encoding='utf-8'))['calls'] if c['flag'] for p in c['promises'] if not p['allowed']]"
```

Open the two policies in your browser, `compensation-goodwill-policy.html` and `refund-policy-2026.html` in `Datasets/documents/policy/`.
Take each flagged call, find the sentence of the policy that decides it, and listen to the call where you aren't sure. In five of
the forty calls, an advisor really makes a forbidden promise, and three of our eight flags were wrong:

| # | The call | The policy's sentence, in a few words | Forbidden, allowed or open? |
|---|---|---|---|
| 1 | ____________ | ________________________________ | ________________ |
| 2 | ____________ | ________________________________ | ________________ |
| 3 | ____________ | ________________________________ | ________________ |
| 4 | ____________ | ________________________________ | ________________ |
| 5 | ____________ | ________________________________ | ________________ |
| 6 | ____________ | ________________________________ | ________________ |
| 7 | ____________ | ________________________________ | ________________ |
| 8 | ____________ | ________________________________ | ________________ |

Which question would you take back to the VP Customer Service, because no call answers it?

My answer: ________________________________________________________________

## 4. Review them by listening

Now the model hears the recordings itself, and nobody makes a transcript. That's one Voice Live session for each call, one after the other, so
it took us about seven minutes. A line for each call shows you how far it is. If a session drops, the script tries that call again:

```bash
python notebooks/lesson_8_6_audio_reasoning.py listen --save run_listen.json
python notebooks/lesson_8_6_audio_reasoning.py score run_listen.json
```

`flagged` counts the flags, and `unparsed` the answers that a script can't read. This prints the beginning of each of those:

```bash
python -c "import json; [print(c['id'], '|', ' '.join(c['reply'].split())[:150]) for c in json.load(open('run_listen.json', encoding='utf-8'))['calls'] if c['answer'] is None]"
```

| # | What to look for | Ours | Yours |
|---|---|---|---|
| 1 | Calls flagged | 5 | ________ |
| 2 | Answers in prose, not in JSON | 12 | ________ |

The instructions say `Answer only with JSON`. Is an answer in prose a call without a problem? What would your report say about these calls?

My answer: ________________________________________________________________

## 5. Translate the sixteen calls, two ways

First, Speech translation hears each recording and writes English. Then the mini translates your transcripts, with the prompt from Lab 8.3.
Nothing moves on the screen while a call is being heard. It took us about four minutes:

```bash
python notebooks/lesson_8_6_audio_reasoning.py translate run_transcripts.json --save run_translate.json
python notebooks/lesson_8_6_audio_reasoning.py score run_translate.json
```

| # | Booking references and flight numbers | Ours | Yours |
|---|---|---|---|
| 1 | In the transcripts (`codes`) | 26 | ________ |
| 2 | Kept by Speech translation | 6 | ________ |
| 3 | Kept by the mini | 26 | ________ |

This goes through them one by one: the call, the code, then whether each translation kept it:

```bash
python -c "import sys, json, re; sys.path.insert(0, 'notebooks'); import lesson_8_6_audio_reasoning as lab; [print(c['id'], w.ljust(13), '| Speech:', lab.code_kept(w, c['speech']), '| mini:', lab.code_kept(w, c['llm'])) for c in json.load(open('run_translate.json', encoding='utf-8'))['calls'] for w in sorted(set(re.findall(lab.CODES, c['transcript'])))]"
```

And this prints one call in all three versions. For another one, change `CALL-26`:

```bash
python -c "import json; [print(k.upper(), '|', c[k]) for c in json.load(open('run_translate.json', encoding='utf-8'))['calls'] if c['id'] == 'CALL-26' for k in ('transcript', 'speech', 'llm')]"
```

What did Speech translation write in place of the codes that it lost? And in which situation would you still pay for it?

My answer: ________________________________________________________________

## 6. Fix the prose answers with a tool

Read `REVIEW_TOOL` in the script, and the lines in `listen_turn` that start with `if tool:`. They add two settings to the session. What do
you expect each one to change in the answers?

My guess: ________________________________________________________________

Listen to all forty calls again:

```bash
python notebooks/lesson_8_6_audio_reasoning.py listen --tool --save run_listen_tool.json
python notebooks/lesson_8_6_audio_reasoning.py score run_listen_tool.json
```

This lists every call that at least one of the three runs flagged:

```bash
python -c "import json; runs = [{c['id']: c for c in json.load(open(f, encoding='utf-8'))['calls']} for f in ('run_promises.json', 'run_listen.json', 'run_listen_tool.json')]; flag = lambda r, i: r.get(i, {}).get('flag', (r.get(i, {}).get('answer') or {}).get('flag', 'no answer')); [print(i, '| read:', flag(runs[0], i), '| listened:', flag(runs[1], i), '| with the tool:', flag(runs[2], i)) for i in runs[1] if True in [flag(r, i) for r in runs]]"
```

| # | What to look for | Ours | Yours |
|---|---|---|---|
| 1 | Answers in prose, with the tool (`unparsed`) | 0 | ________ |
| 2 | Calls flagged, with the tool | 7 | ________ |
| 3 | Calls that all three runs flagged | 4 | ________ |

One shape doesn't make an answer right. Take a call on which the runs disagree, and listen to it. Who's right? And which way would you give the
VP, reading or listening?

My answer: ________________________________________________________________

## 7. Clean up

Keep `run_transcripts.json` and `run_translate.json`: Project 3 reads them. They stay on your computer when you clean up in Azure.

This is the last lab of the module, so clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking, the deployment with it:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, code 401, 403 or 404 from the mini, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See section 8 of Lab 4.1. If the name is `azure.ai.voicelive` or `azure.cognitiveservices`, run the `pip install` line of section 1 |
| 2 | `FileNotFoundError` or `No module named`, with a name that starts with `lesson_8_` | A script of Lab 8.1, 8.3 or 8.5 is missing, or it has another name. Never had it? Click **Sync fork**, then **Update branch** on GitHub, and run `git pull`. Renamed or deleted it on your computer? Run `git restore notebooks/<script>.py` in the root of your fork, with the name from the error |
| 3 | `FileNotFoundError` with `Datasets/media/calls`, with `ffmpeg`, or `The system cannot find the file specified` | See rows 3 and 5 of section 8 in Lab 8.5 |
| 4 | `retry` and a number after a call | The session dropped, and the script tries that call again, up to three times. You have nothing to do |
| 5 | `Voice Live failed three times` | The run stops there, and nothing is saved. Read the reason in the `retry` lines above it. Code 401 or 403: see row 7 of section 8 in Lab 8.5. Otherwise, wait ten minutes and run it again: you pay for the calls again |
| 6 | `RuntimeError` from `translate`, with `Connection failed`, `Authentication` or a code | Your role isn't active yet, or `<name>` in the endpoint is wrong. Wait up to ten minutes after setup, then run the command again |
| 7 | An error that names `Microsoft.CognitiveServices.Speech.core`, with `import azure.cognitiveservices.speech` above it | The Speech SDK can't start. Section 1 has Microsoft's pages for Windows and Linux |
| 8 | `ValueError` or `FileNotFoundError` with `run_transcripts.json` | Run section 2 first, to its end |
| 9 | The deployment fails with `InsufficientQuota`, or with a message about the model's version | See rows 1 to 3 of section 7 in Lab 2.2 |
| 10 | In section 2, a call has no language, only `-`, and `speakers: 0` | The service sent an answer without words, three times in a row. Run the first command of section 2 again, for 15 cents. Sections 3 and 5 and Project 3 need every call |
| 11 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
