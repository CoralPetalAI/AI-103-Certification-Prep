<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Lab 8.5: The Voice of the Agent

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 8.5

The VP Customer Service wants the storm week's calls in writing, with the airline's own terms right. Transcribe ten calls twice, without and
with the VP's list of terms, and measure what the list changed. Then give the disruption agent a voice, and run one turn of a phone call with
it. This lab costs about 15 to 20 cents, with the portal steps and three Voice Live turns, and it needs no model deployment.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4, 1.5, 7.3, 8.1 |
| 2 | [Transcribe the calls, without and with the terms](#2-transcribe-the-calls-without-and-with-the-terms) | 8.5.3, 8.5.4 |
| 3 | [Score both runs](#3-score-both-runs) | 8.5.4 |
| 4 | [Speak the agent's reply](#4-speak-the-agents-reply) | 8.5.6 |
| 5 | [Run one Voice Live turn](#5-run-one-voice-live-turn) | 8.5.7 |
| 6 | [Print the custom speech steps](#6-print-the-custom-speech-steps) | 8.5.5 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

> [!NOTE]
> We ran the calls to Azure Speech and Voice Live once each, on December 19 and 21, 2026, on a Mac, in a project of our own. The numbers
> under "ours" come from those runs. On December 24, we ran sections 2 to 6 again with these commands. The words of the transcripts
> and all scores were the same, and the agent said something else each time. We tried the commands on a Mac only, not on Windows or Linux.

## 1. Before you start

- Your fork and its `.venv` from Lesson 1.4, and the data from Lesson 1.5.
- The calls in `Datasets/media/calls/`. `python generate_data.py` downloads them as its last step. Skipped it? Run
  `python generate_data.py --extras-only`.
- The scripts `notebooks/lesson_8_5_voice_agent.py` and `notebooks/lesson_8_1_extract_messages.py`: the first one signs in through the second.
  Not in your fork yet? Open your fork on GitHub, click **Sync fork**, then **Update branch**, and run `git pull`.
- ffmpeg, the free program from Lab 7.3. Not on your computer yet? Section 1 of `Resources/Lab 7.3 - The Winter Reel.md` shows how to install
  it on Windows, Mac and Linux.

Open a terminal in the root of your fork, and switch your environment on:

**Windows**

```powershell
.venv\Scripts\Activate.ps1
```

**Mac and Linux**

```bash
source .venv/bin/activate
```

The first command must print a version. If it doesn't, open a new terminal, so that it finds ffmpeg. The second one adds the packages for
Speech and Voice Live, if your environment doesn't have them yet:

```bash
ffmpeg -version
python -m pip install -r requirements.txt
```

Set up your lab in Azure. If it's still there from an earlier lab, go to the endpoint variable. Setup can take 15 minutes or more when Azure
is slow:

```bash
az login
python labs/lab_env.py setup
```

Setup prints a `name` and a `projectEndpoint`. It also gives you the **Foundry User** role, and that can take up to ten minutes to
work. Azure Speech and Voice Live run on the same resource, and Voice Live brings its own model, so there's nothing to deploy.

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
([Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)), read on December 23, 2026:

| # | What you pay for | US dollars | This lab |
|---|---|---|---|
| 1 | Fast transcription | 0.36 for an hour of audio | 9.2 cents, for 7.7 minutes twice |
| 2 | Text to speech, neural voice | 15.00 for a million characters | Half a cent |
| 3 | Voice Live, Standard, with Azure speech in and out | At most 0.026 in and 0.048 out for a thousand tokens | One to three cents a turn, and section 5 runs three |

The portal steps in sections 2 and 4 add about two cents.

You pay again whenever you run one of these commands. Nothing costs money while it's idle.

Every command in this lab is one line. If you're reading the PDF, copy the long ones from `Resources/Lab 8.5 - The Voice of the Agent.md` in your fork.

## 2. Transcribe the calls, without and with the terms

Look at the VP's list first, in `Datasets/documents/engagement/airline-terms.md`. How many of these terms will the service get wrong without it?

My guess: ________________________________________________________________

### By hand, in the portal

First transcribe one call yourself, for about a cent and a half:

1. On your project's home page in the [Foundry portal](https://ai.azure.com), click **Services**, then **Speech**, then **Speech to text**.
2. Upload `Datasets/media/calls/CALL-01.mp3`. The transcription starts by itself.
3. Read the call under **Transcript**. Find the booking reference. Is it written as six characters? ________
4. Open **JSON**: that's what your app would get. Then open **Call service**, and compare the code there with `fast_transcribe` in the script. Is
   it the same service? ________

### All ten with the script

Each command sends the ten calls, one after the other. The second one sends the 29 terms with every call:

```bash
python notebooks/lesson_8_5_voice_agent.py transcribe --save run_transcribe.json
python notebooks/lesson_8_5_voice_agent.py transcribe --phrases --save run_transcribe_phrases.json
```

Now read one call as the service heard it: the speaker, the second in which a phrase starts, and its words. Play
`Datasets/media/calls/CALL-01.mp3` while you read:

```bash
python -c "import json; [print(p['speaker'], round(p['offset_ms'] / 1000, 1), p['text']) for c in json.load(open('run_transcribe.json', encoding='utf-8'))['calls'] if c['id'] == 'CALL-01' for p in c['phrases']]"
```

| # | What to check in CALL-01 | Yours |
|---|---|---|
| 1 | Which speaker number is the advisor? | ________________________________ |
| 2 | Does any phrase have the wrong speaker? | ________________________________ |
| 3 | Words that are wrong, missing or added | ________________________________ |

## 3. Score both runs

This calls no service. It compares the two runs word by word, counts every term, and looks each booking reference up in the bookings table.
Reading the tables can take a minute:

```bash
python notebooks/lesson_8_5_voice_agent.py score --transcripts run_transcribe.json --phrase-run run_transcribe_phrases.json --save run_score.json
```

This prints the part to read: every term that was heard, with its count without and with the list, and each call's booking reference:

```bash
python -c "import json; s = json.load(open('run_score.json', encoding='utf-8')); a, b = s['terms_heard']['base'], s['terms_heard']['phrase_list']; print('words changed by the list:', s['words_changed_by_phrase_list']); [print(t.ljust(18), a[t], b[t]) for t in a if a[t] or b[t]]; print('all terms'.ljust(18), sum(a.values()), sum(b.values())); [print(r['id'], r['heard'], 'in the bookings' if r['ok'] else 'NOT FOUND') for r in s['booking_references']]"
```

| # | What to look for | Ours | Yours |
|---|---|---|---|
| 1 | Words changed by the list | 0 | ________ |
| 2 | `Nexa Air`, without and with the list | 29 and 29 | ________ |
| 3 | All terms, without and with the list | 46 and 46 | ________ |
| 4 | Booking references found in the bookings table | 7 of 10 | ________ |

**One term is missing.** The advisor in CALL-01 says a term of the list, and our transcript missed it, with the list too. Which one is it,
and what did yours write?

My answer: ________________________________________________________________

**Repair a booking reference.** Travelers spell it letter by letter, and one letter can sound like a word. Take each call that says
`NOT FOUND`. To see what its transcript has, run the last command of section 2 with that call's name in place of `CALL-01`. Then listen to
the traveler, and write down the six characters. Ours were CALL-01, near second 19, and CALL-21 and CALL-23, near second 10. Look your
code up, in place of `<CODE>`. An empty list, `[]`, means that no booking has it:

```bash
python -c "import sys; sys.path.insert(0, 'Nexa-Air-Data-Scripts'); from nexa.db import connect; print(connect().execute('SELECT pnr FROM bookings WHERE pnr = ?', ['<CODE>']).fetchall())"
```

| # | The call | What the transcript has | What you heard | In the bookings? |
|---|---|---|---|---|
| 1 | ____________ | ________________ | ________________ | ________ |
| 2 | ____________ | ________________ | ________________ | ________ |
| 3 | ____________ | ________________ | ________________ | ________ |

You could repair these by ear. The agent can't. What should it say to the traveler when the lookup finds nothing?

My answer: ________________________________________________________________

## 4. Speak the agent's reply

### Hear a voice in the portal

Trying a voice costs under a cent:

1. On your project's home page in the [Foundry portal](https://ai.azure.com), click **Services**, then **Speech**, then **Text to speech**. Then
   open the tab **Playground**.
2. Paste the agent's reply, the one in `REPLY`:

   ```text
   I'm sorry your flight was canceled. I can look for the next flight with seats right away. Could you give me your booking reference? An advisor will confirm any refund or voucher.
   ```

3. Choose a voice, and click **Play**. Ava is the one our script uses. Then try another one. Which one would you want to hear after a canceled
   flight?

   My answer: ________________________________________________________________

### Speak it with the script

Read `REPLY` and `run_speak` in the script: the reply, wrapped in SSML, with a voice and a speed. One request makes the audio:

```bash
python notebooks/lesson_8_5_voice_agent.py speak --save run_speak.json
```

Play `notebooks/agent_reply.wav`. Ours has 11.06 seconds for 178 characters. The command printed yours as `audio_seconds`: ________

Want to hear a change? Edit `REPLY` or `rate="-5%"`, save, and run it again. The new file replaces the old one, for half a cent. Write "and"
in the reply, never `&`: in SSML, that character starts a code.

## 5. Run one Voice Live turn

Read `AGENT_INSTRUCTIONS` and `voice_turn` in the script. What may the agent never promise? The first command cuts the traveler's first turn
out of CALL-02, streams it in, and saves the answer. The second one prints what to read:

```bash
python notebooks/lesson_8_5_voice_agent.py voice --transcripts run_transcribe.json --save run_voice.json
python -c "import json; r = json.load(open('run_voice.json', encoding='utf-8')); [print(k.ljust(20), r[k]) for k in ('turn_seconds', 'heard', 'said', 'reply_audio_seconds', 'status')]"
```

Play `notebooks/voice_live_reply.wav`. The model writes its own words, so yours can differ. Run it three times and compare. A short answer
costs one cent, and 20 seconds of talking cost more than two:

| # | What to check | Ours | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|---|
| 1 | Flight, city and date heard right | Yes | ________ | ________ | ________ |
| 2 | Asks for the booking reference | Yes | ________ | ________ | ________ |
| 3 | Promises something | No | ________ | ________ | ________ |
| 4 | Seconds of audio | 4.33, and on December 24 between 4 and 22 | ________ | ________ | ________ |

The instructions forbid a promise. What else would you put between this agent and a real traveler?

My answer: ________________________________________________________________

The portal has a playground for Voice Live, too, under **Services**. There, you talk to it through your microphone. You pay for that as well, so
end the session when you're done.

## 6. Print the custom speech steps

This prints a plan. It calls no service, and nothing is trained:

```bash
python notebooks/lesson_8_5_voice_agent.py custom
```

In the same price list, training a model costs $10 a compute hour. A hosted endpoint costs 5.4 cents an hour, about $39 a month, whether
anyone calls it or not, and transcribing with your own model costs $1.20 for an hour of audio in real time. Now answer the VP with your own
numbers: would you train a model for the airline terms? And which measurement would change your mind?

My answer: ________________________________________________________________

## 7. Clean up

The lab costs nothing while it's idle. Doing Lab 8.6 today? Then keep it, and clean up at the end of that lab. The `run_` files and the two
audio files stay on your computer either way.

Otherwise clean up now. Cleanup deletes the whole group `rg-ai103-lab` without asking:

```bash
python labs/lab_env.py cleanup
```

It takes a few minutes. Wait for the last line, `nothing left from the labs`.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `No module named`, `can't open file`, `No CSV files in`, `Connection error`, a sign-in error, or `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` | See section 8 of Lab 4.1. If the name is `azure.ai.voicelive`, run the `pip install` line of section 1 |
| 2 | `FileNotFoundError` with `lesson_8_1_extract_messages.py` in the path | The script of Lab 8.1 is missing, or it has another name. Never had it? Click **Sync fork**, then **Update branch** on GitHub, and run `git pull`. Renamed or deleted it on your computer? Run the first command under this table, in the root of your fork |
| 3 | `FileNotFoundError` with `Datasets/media/calls` in the path | The calls are missing. Run `python generate_data.py --extras-only` in the root of your fork |
| 4 | `FileNotFoundError` with `run_transcribe.json` or `run_transcribe_phrases.json` | Run both commands of section 2 first. If `notebooks` is in the path, your command needs `--transcripts` and `--phrase-run`, as printed |
| 5 | `FileNotFoundError` with `ffmpeg`, or `The system cannot find the file specified` | ffmpeg isn't installed, or this terminal was open before you installed it. Open a new one |
| 6 | `HTTPError: 401` or `HTTPError: 403` | Your role isn't active yet. Wait up to ten minutes after setup, then run the command again |
| 7 | Only `voice` stops with code 401 or 403 | **Foundry User** was enough for us on December 24. If it still isn't for you ten minutes after setup: Microsoft's page on Voice Live names a second role, **Cognitive Services User**. The second command under this table gives it to you. Then wait up to ten minutes again |
| 8 | `CERTIFICATE_VERIFY_FAILED` | The script brings its own certificates, unless `SSL_CERT_FILE` is already set in your terminal. Open a new terminal without it |
| 9 | Setup or cleanup stops with an error | See section 8 of the Setup Guide |

```bash
git restore notebooks/lesson_8_1_extract_messages.py
```

```bash
az role assignment create --assignee "$(az ad signed-in-user show --query id --output tsv)" --role "Cognitive Services User" --scope "$(az cognitiveservices account show -g rg-ai103-lab -n <name> --query id --output tsv)"
```

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
