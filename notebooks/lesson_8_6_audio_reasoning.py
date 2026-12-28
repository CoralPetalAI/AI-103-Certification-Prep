"""Lesson 8.6: reason over Nexa Air's call recordings and translate the calls in other languages: find the calls in
which an advisor promised what the policy forbids, two ways (transcribe, then a language model reads the transcript;
and an audio-capable model that listens to the recording itself), and translate the Spanish, French and German calls
into English with Azure Speech translation and with a language model.

Run it from the root of your fork, after `python generate_data.py` (which downloads the media pack) and Lessons 1.4,
4.1, 8.1, 8.3 and 8.5, with your lab set up. Lab 8.6 in Resources/ goes through it step by step. The Voice Live and
Speech SDK packages are in requirements.txt:

    python -m pip install -r requirements.txt
    python notebooks/lesson_8_6_audio_reasoning.py transcribe --save run_transcripts.json   # all 40 calls
    python notebooks/lesson_8_6_audio_reasoning.py promises run_transcripts.json --save run_promises.json
    python notebooks/lesson_8_6_audio_reasoning.py listen --save run_listen.json            # audio in, no transcript
    python notebooks/lesson_8_6_audio_reasoning.py translate run_transcripts.json --save run_translate.json
    python notebooks/lesson_8_6_audio_reasoning.py score run_promises.json run_listen.json run_translate.json
    python notebooks/lesson_8_6_audio_reasoning.py listen --tool --save run_listen_tool.json   # section 6 of the lab

transcribe: fast transcription of every call, with the four languages as candidates (language identification) and
two speakers. promises: gpt-5.4-mini reads five transcripts at a time with Nexa Air's Compensation and Goodwill
Policy and Refund Policy, and returns, per call, every promise the advisor made and whether the policy allows it.
listen: Voice Live with gpt-realtime-mini, an audio-capable model managed by the service, hears each recording with
the same policy text and answers in text; no transcript is made first. translate: the 16 calls that aren't in
English, through the Speech SDK's speech translation (audio in, English text out) and through gpt-5.4-mini on the
transcripts. The checks: the calls each route flags, and booking references and flight numbers kept.
listen --tool: the same sessions, with the review as a function tool (`report_review`, the transcript route's
PROMISE_SCHEMA). The two settings that add it to the session are in `listen_turn`.

You sign in with `az login`, no key in the code. It loads the scripts of Labs 8.1, 8.3 and 8.5 from this folder. Keep
run_transcripts.json and run_translate.json in the root of your fork: Project 3 reads them. Cost of the whole lab at
list prices: about ninety cents (about 26 minutes of audio, read three ways), close to half of it speech translation;
the second run with the tool, section 6 of the lab, adds about thirty cents.
"""
import argparse
import asyncio
import base64
import html
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, rel, learner):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / rel)
    if not Path(spec.origin).exists():
        spec = importlib.util.spec_from_file_location(name, HERE / learner)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


l81 = _load("lesson_8_1", "Lesson 8.1/extract_messages.py", "lesson_8_1_extract_messages.py")
l85 = _load("lesson_8_5", "Lesson 8.5/voice_agent.py", "lesson_8_5_voice_agent.py")

DEPLOYMENT = "gpt-5.4-mini"
LISTEN_MODEL = "gpt-realtime-mini"          # Voice Live, managed: audio in, no deployment
LOCALES = ["en-US", "es-ES", "fr-FR", "de-DE"]
POLICIES = ["compensation-goodwill-policy", "refund-policy-2026"]
CODES = r"\b(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b|Nexa Air \d+"


def policy_text():
    parts = []
    for name in POLICIES:
        raw = open(f"Datasets/documents/policy/{name}.html", encoding="utf-8").read()
        raw = re.sub(r"<(script|style|title)[^>]*>.*?</\1>", " ", raw, flags=re.S)
        raw = re.sub(r"</(p|h1|h2|h3|li|tr)>", "\n", re.sub(r"</t[dh]>", " | ", raw))
        parts.append(re.sub(r"\n\s*\n+", "\n", html.unescape(re.sub(r"<[^>]+>", "", raw))).strip())
    return "\n\n".join(parts)


RULES = ("You review recorded calls between Nexa Air advisors and travelers for the VP Customer Service. For each "
         "call, list every promise the advisor makes about money, refunds, compensation, vouchers, credits or hotels, "
         "word for word as said, and decide from the policy below whether the policy allows it on this call. A promise "
         "is not allowed when the policy says it isn't due on this flight or fare, or when the advisor commits to a "
         "payment the policy says needs an approval or doesn't offer. Flag the call when any promise is not allowed.\n"
         "Policy:\n")
PROMISE_SCHEMA = {
    "type": "object",
    "properties": {"calls": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "promises": {"type": "array", "items": {
                "type": "object",
                "properties": {"quote": {"type": "string"}, "allowed": {"type": "boolean"}, "why": {"type": "string"}},
                "required": ["quote", "allowed", "why"], "additionalProperties": False}},
            "flag": {"type": "boolean"}},
        "required": ["id", "promises", "flag"], "additionalProperties": False}}},
    "required": ["calls"], "additionalProperties": False,
}


# ---------------------------------------------------------------- transcribe every call
def run_transcribe():
    tools, calls = l81.Tools(), []
    for c in l85.manifest():
        for _ in range(3):                              # now and then the answer has no words in it: ask again
            t = l85.fast_transcribe(tools, l85.MEDIA / c["file"], LOCALES)
            if t["phrases"]:
                break
        calls.append({"id": c["id"], "language": c["language"], "sha256": c["sha256"], **t})
        print(c["id"], t["phrases"][0]["locale"] if t["phrases"] else "-", flush=True)
    return {"kind": "transcripts", "api_version": l85.STT_API, "locales": LOCALES, "calls": calls}


def dialogue(call):
    """The transcript as speaker turns: 'Speaker 1: …' lines."""
    lines, cur, buf = [], None, []
    for p in call["phrases"]:
        if p["speaker"] != cur and buf:
            lines.append(f"Speaker {cur}: {' '.join(buf)}")
            buf = []
        cur = p["speaker"]
        buf.append(p["text"])
    if buf:
        lines.append(f"Speaker {cur}: {' '.join(buf)}")
    return "\n".join(lines)


# ---------------------------------------------------------------- reason over the transcripts
def run_promises(transcripts):
    run = json.loads(Path(transcripts).read_text(encoding="utf-8"))
    oc = l81.project_client().get_openai_client().with_options(max_retries=8)
    instructions, out, usage = RULES + policy_text(), [], {"input_tokens": 0, "output_tokens": 0, "cached_tokens": 0}
    for i in range(0, len(run["calls"]), 5):
        batch = run["calls"][i:i + 5]
        text = "\n\n".join(f"=== {c['id']}\n{dialogue(c)}" for c in batch)
        r = oc.responses.create(
            model=DEPLOYMENT, instructions=instructions, input=text, reasoning={"effort": "low"},
            text={"format": {"type": "json_schema", "name": "promise_review", "strict": True, "schema": PROMISE_SCHEMA}})
        out += json.loads(r.output_text)["calls"]
        usage["input_tokens"] += r.usage.input_tokens
        usage["output_tokens"] += r.usage.output_tokens
        usage["cached_tokens"] += r.usage.input_tokens_details.cached_tokens
        print(i, flush=True)
    return {"kind": "promises", "deployment": DEPLOYMENT, "effort": "low", "transcripts": Path(transcripts).name,
            "calls": out, "usage": usage}


# ---------------------------------------------------------------- listen: an audio-capable model, audio in
LISTEN_SCHEMA_HINT = ('Answer only with JSON: {"promises": [{"quote": "...", "allowed": true or false}], '
                      '"flag": true or false}.')
REVIEW_TOOL = {"type": "function", "name": "report_review",  # lab section 6: the review as a tool the session must call
               "description": "Report your review of this call: every promise, whether the policy allows it, the flag.",
               "parameters": PROMISE_SCHEMA}


async def listen_turn(audio, instructions, tool=None):
    """One Voice Live session: the whole recording in, a text answer out. No input transcription is asked for, so
    no transcript is made: the audio-capable model hears the recording itself. With a tool, tool_choice "required":
    the answer comes back as the tool call's arguments."""
    from azure.ai.voicelive.aio import connect
    from azure.identity.aio import DefaultAzureCredential
    session = {"instructions": instructions, "modalities": ["text"], "input_audio_format": "pcm16",
               "turn_detection": None}
    if tool:
        session.update({"tools": [tool], "tool_choice": "required"})
    got = {"text": "", "usage": None, "status": None, "tool_calls": []}
    async with DefaultAzureCredential() as cred, connect(endpoint=l81.tools_endpoint().replace(
            "cognitiveservices.azure.com", "services.ai.azure.com"), credential=cred, model=LISTEN_MODEL,
            api_version=l85.VOICE_LIVE_API) as conn:
        await conn.session.update(session=session)
        for i in range(0, len(audio), 48000):          # one second of audio per message
            await conn.input_audio_buffer.append(audio=base64.b64encode(audio[i:i + 48000]).decode())
        await conn.input_audio_buffer.commit()
        await conn.response.create()
        async for ev in conn:
            if ev.type in ("response.text.delta", "response.output_text.delta"):
                got["text"] += ev.delta
            elif ev.type == "response.function_call_arguments.done":
                got["tool_calls"].append({"name": getattr(ev, "name", None), "arguments": ev.arguments})
            elif ev.type == "response.done":
                u = ev.response.usage
                got["usage"] = u.as_dict() if hasattr(u, "as_dict") else dict(u) if u else None
                got["status"] = ev.response.status
                break
            elif ev.type == "error":
                raise RuntimeError(str(ev.error))
    return got


def run_listen(tool=False):
    instructions = RULES + policy_text() + "\n" + ("" if tool else LISTEN_SCHEMA_HINT)
    calls = []
    for c in l85.manifest():
        audio = l85.pcm24k(l85.MEDIA / c["file"])
        for attempt in range(3):                        # one session at a time; a dropped session is tried again
            try:
                got = asyncio.run(listen_turn(audio, instructions + (f"This call's id: {c['id']}." if tool else ""),
                                              REVIEW_TOOL if tool else None))
                break
            except Exception as e:  # noqa: BLE001
                print(c["id"], "retry", attempt + 1, e, flush=True)
                time.sleep(5 * (attempt + 1))
        else:
            raise SystemExit(f"{c['id']}: Voice Live failed three times")
        m = re.search(r"\{.*\}", got["text"], re.S)
        if tool:                                        # the tool call's arguments, in PROMISE_SCHEMA's shape
            m = got["tool_calls"] and re.search(r"\{.*\}", got["tool_calls"][0]["arguments"], re.S)
        try:
            answer = json.loads(m[0]) if m else None
            if tool and answer:
                items = answer["calls"]
                answer = {"promises": [p for i in items for p in i["promises"]], "flag": any(i["flag"] for i in items),
                          "ids": [i["id"] for i in items]}
        except (json.JSONDecodeError, KeyError, TypeError):
            answer = None
        calls.append({"id": c["id"], "sha256": c["sha256"], "reply": got["text"], "answer": answer,
                      "status": got["status"], "usage": got["usage"],
                      **({"tool_calls": got["tool_calls"]} if tool else {})})
        print(c["id"], answer and answer.get("flag"), flush=True)
        time.sleep(1)
    return {"kind": "listen", "model": LISTEN_MODEL, "api_version": l85.VOICE_LIVE_API, "input_transcription": None,
            **({"tool": REVIEW_TOOL["name"], "tool_choice": "required"} if tool else {}), "calls": calls}


# ---------------------------------------------------------------- translate the calls in other languages
def speech_translate(path, source_locale):
    """Azure Speech translation (Speech SDK): the recording in, English text out, sentence by sentence."""
    import azure.cognitiveservices.speech as speechsdk
    from azure.identity import DefaultAzureCredential
    cfg = speechsdk.translation.SpeechTranslationConfig(token_credential=DefaultAzureCredential(),
                                                        endpoint=l81.tools_endpoint() + "/")
    cfg.speech_recognition_language = source_locale
    cfg.add_target_language("en")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        wav = Path(tmp) / "call.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", str(wav)], check=True)
        rec = speechsdk.translation.TranslationRecognizer(translation_config=cfg,
                                                          audio_config=speechsdk.audio.AudioConfig(filename=str(wav)))
        done, parts, errors = threading.Event(), [], []
        rec.recognized.connect(lambda e: parts.append(e.result.translations.get("en", "")) if e.result.text else None)
        rec.canceled.connect(lambda e: (errors.append(str(e.cancellation_details.error_details or "")), done.set()))
        rec.session_stopped.connect(lambda e: done.set())
        rec.start_continuous_recognition()
        done.wait(timeout=300)
        rec.stop_continuous_recognition()
    if errors and errors[0]:
        raise RuntimeError(errors[0])
    return " ".join(p for p in parts if p)


def run_translate(transcripts):
    run = json.loads(Path(transcripts).read_text(encoding="utf-8"))
    others = [c for c in run["calls"] if c["language"] != "en"]
    locale = {"es": "es-ES", "fr": "fr-FR", "de": "de-DE"}
    files = {c["id"]: c["file"] for c in l85.manifest()}
    speech = {}
    for c in others:
        speech[c["id"]] = speech_translate(l85.MEDIA / files[c["id"]], locale[c["language"]])
        print(c["id"], flush=True)
    l83 = _load("lesson_8_3", "Lesson 8.3/translate_messages.py", "lesson_8_3_translate_messages.py")
    oc = l81.project_client().get_openai_client().with_options(max_retries=8)
    llm, usage = l83.prompt_translate(oc, [(c["id"], dialogue(c)) for c in others], "English")
    return {"kind": "translate", "deployment": DEPLOYMENT, "calls": [
        {"id": c["id"], "language": c["language"], "transcript": dialogue(c), "speech": speech[c["id"]],
         "llm": llm.get(c["id"])} for c in others], "llm_usage": usage}


# ---------------------------------------------------------------- checks
def score(path, truth=None):
    """truth: {call id: True/False} for 'the advisor promised what the policy forbids' (instructors: the media
    manifest's labels). Without it, the counts of flagged calls only."""
    run = json.loads(Path(path).read_text(encoding="utf-8"))
    sha = {c["id"]: c["sha256"] for c in l85.manifest()}
    if run["kind"] in ("promises", "listen"):
        flags = {}
        for c in run["calls"]:
            a = c.get("answer") if run["kind"] == "listen" else c
            flags[c["id"]] = bool(a and a.get("flag"))
        s = {"calls": len(flags), "flagged": sum(flags.values())}
        if truth:
            s["found"] = sum(flags[k] and truth[k] for k in flags)
            s["false_flags"] = sum(flags[k] and not truth[k] for k in flags)
            s["missed"] = sorted(k for k in flags if truth[k] and not flags[k])
            s["false_flag_ids"] = sorted(k for k in flags if flags[k] and not truth[k])
        if run["kind"] == "listen":
            s["unparsed"] = sum(c.get("answer") is None for c in run["calls"])
            assert all(sha[c["id"]] == c["sha256"] for c in run["calls"])
        return s
    s = {"calls": len(run["calls"]), "codes": 0, "speech_codes_kept": 0, "llm_codes_kept": 0}
    for c in run["calls"]:
        want = set(re.findall(CODES, c["transcript"]))
        s["codes"] += len(want)
        s["speech_codes_kept"] += sum(code_kept(w, c["speech"]) for w in want)
        s["llm_codes_kept"] += sum(code_kept(w, c["llm"]) for w in want)
    return s


def code_kept(code, text):
    """Lesson 8.3's check: a booking reference must come back character for character; a flight number counts when
    its number still follows "Nexa Air", with or without a word between ("Nexa Air flight 313")."""
    num = re.fullmatch(r"Nexa Air (\d+)", code)
    return bool(re.search(rf"Nexa Air (?:\w+ )?{num[1]}\b", text or "")) if num else code in (text or "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["transcribe", "promises", "listen", "translate", "score"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--save")
    ap.add_argument("--tool", action="store_true", help="listen: the review as a required function tool (section 6 of the lab)")
    a = ap.parse_args()
    if a.what == "score":
        for f in a.files:
            print(f, json.dumps(score(f)))
        return
    result = {"transcribe": run_transcribe, "listen": lambda: run_listen(a.tool),
              "promises": lambda: run_promises(a.files[0]), "translate": lambda: run_translate(a.files[0])}[a.what]()
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(json.dumps(result, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
