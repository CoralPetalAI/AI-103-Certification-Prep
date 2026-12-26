"""Lesson 8.5: speech in, speech out for Nexa Air's disruption agent: speech to text with Azure Speech fast
transcription (with and without a phrase list of airline terms), text to speech with an Azure neural voice, and
speech as an agent modality with the Voice Live API, all in Foundry Tools on your own Foundry resource.

Run it from the root of your fork, after `python generate_data.py` (which downloads the media pack) and Lessons 1.4
and 4.1, with your lab set up. Lab 8.5 in Resources/ goes through it step by step. The Voice Live and Speech SDK
packages are in requirements.txt (Lesson 8.6 uses them too):

    python -m pip install -r requirements.txt
    python notebooks/lesson_8_5_voice_agent.py transcribe --save run_transcribe.json            # 10 calls
    python notebooks/lesson_8_5_voice_agent.py transcribe --phrases --save run_transcribe_phrases.json
    python notebooks/lesson_8_5_voice_agent.py score --transcripts run_transcribe.json --phrase-run run_transcribe_phrases.json --save run_score.json
    python notebooks/lesson_8_5_voice_agent.py speak --save run_speak.json                      # one reply, aloud
    python notebooks/lesson_8_5_voice_agent.py voice --transcripts run_transcribe.json --save run_voice.json   # one turn
    python notebooks/lesson_8_5_voice_agent.py custom                   # custom speech: the steps (no call)

The ten calls: the English calls of the storm week (21 to 27 December 2026) in the media pack, two speakers each.
The phrase list is the VP Customer Service's airline-terms list (Datasets/documents/engagement/airline-terms.md).
`score` calls no service. It compares the two saved transcribe runs: the words that differ, how often each airline
term was heard, and each call's booking reference checked against the bookings table. `voice` cuts the traveler's
first turn out of one call (the speaker and times from `transcribe`), sends it to Voice Live as audio, and saves what
the agent heard, what it said and its audio. Without --transcripts and --phrase-run, both commands look for the saved
runs in notebooks/. `custom` prints the steps of a custom speech model trained on the airline terms: it trains and
hosts a model you pay for by the hour, so it is named here, not run (measure first: `score`).

You sign in with `az login`, no key in the code: fast transcription, text to speech and Voice Live take a Microsoft
Entra token. Voice Live models are managed by the service: no model deployment is needed. ffmpeg converts the MP3
calls to the 24 kHz PCM audio Voice Live expects. It loads lesson_8_1_extract_messages.py from this folder for its
sign-in. Cost of the calls here at list prices: about eleven cents, most of it the two transcription runs.
"""
import argparse
import asyncio
import base64
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import certifi

os.environ.setdefault("SSL_CERT_FILE", certifi.where())   # the Voice Live WebSocket checks TLS with this bundle
sys.path.insert(0, "Nexa-Air-Data-Scripts")

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("lesson_8_1", HERE.parent / "Lesson 8.1" / "extract_messages.py")
if not Path(_spec.origin).exists():
    _spec = importlib.util.spec_from_file_location("lesson_8_1", HERE / "lesson_8_1_extract_messages.py")
l81 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(l81)

MEDIA = Path("Datasets/media")
STT_API = "2025-10-15"
VOICE_LIVE_API = "2025-10-01"
VOICE_MODEL = "gpt-5-mini"                 # managed by Voice Live (Standard tier): Azure speech in, Azure voice out
AGENT_VOICE = "en-US-AvaMultilingualNeural"
CALL_FOR_VOICE = "CALL-02"
AGENT_INSTRUCTIONS = (
    "You are Nexa Air's disruption assistant on the phone. Speak in short, plain sentences. Never promise a refund, "
    "compensation, a voucher or a hotel: say an advisor will confirm. Ask for the booking reference if you don't have "
    "it. Offer to look for the next flight.")
REPLY = ("I'm sorry your flight was canceled. I can look for the next flight with seats right away. "
         "Could you give me your booking reference? An advisor will confirm any refund or voucher.")


def manifest():
    """The media pack's call list (id, language, file, seconds, flight date) from its manifest."""
    p = Path("Nexa-Air-Data-Scripts/media/media_public_manifest.json")
    return json.loads(p.read_text(encoding="utf-8"))["calls"]


def storm_calls():
    return [c for c in manifest() if c["language"] == "en" and "2026-12-21" <= c["flight_date"] <= "2026-12-27"]


def airline_terms():
    text = Path("Datasets/documents/engagement/airline-terms.md").read_text(encoding="utf-8")
    body = text.split("\n", 3)[-1]
    return [t.strip() for t in body.replace("\n", " ").split(";") if t.strip()]


# ---------------------------------------------------------------- speech to text: fast transcription
def fast_transcribe(tools, path, locales, phrases=None, speakers=2):
    definition = {"locales": locales, "diarization": {"enabled": True, "maxSpeakers": speakers}}
    if phrases:
        definition["phraseList"] = {"phrases": phrases}
    with open(path, "rb") as f:
        f = f.read()  # the bytes, so that a second try sends the whole recording again
        r = tools.call("POST", f"/speechtotext/transcriptions:transcribe?api-version={STT_API}",
                       files={"audio": (path.name, f, "audio/mpeg"),
                              "definition": (None, json.dumps(definition), "application/json")})
    b = r.json()
    return {"duration_ms": b["durationMilliseconds"], "text": b["combinedPhrases"][0]["text"] if b["combinedPhrases"] else "",
            "phrases": [{"speaker": p.get("speaker"), "locale": p.get("locale"), "offset_ms": p["offsetMilliseconds"],
                         "duration_ms": p["durationMilliseconds"], "confidence": p.get("confidence"), "text": p["text"]}
                        for p in b["phrases"]]}


def run_transcribe(phrases):
    tools, calls = l81.Tools(), []
    terms = airline_terms() if phrases else None
    for c in storm_calls():
        t = fast_transcribe(tools, MEDIA / c["file"], ["en-US"], terms)
        calls.append({"id": c["id"], "sha256": c["sha256"], **t})
        print(c["id"], len(t["text"].split()), "words", flush=True)
    return {"kind": "transcribe", "api_version": STT_API, "phrase_list": terms, "calls": calls}


# ---------------------------------------------------------------- text to speech: an Azure neural voice
def run_speak():
    """Text to speech REST on the resource's custom domain, with a Microsoft Entra token; 24 kHz 16-bit WAV."""
    tools = l81.Tools()
    ssml = (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
            f'<voice name="{AGENT_VOICE}"><prosody rate="-5%">{REPLY}</prosody></voice></speak>')
    r = tools.call("POST", "/tts/cognitiveservices/v1", data=ssml.encode("utf-8"),
                   headers_extra={"Content-Type": "application/ssml+xml",
                                  "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm"})
    out = HERE / "agent_reply.wav"
    out.write_bytes(r.content)
    return {"kind": "speak", "voice": AGENT_VOICE, "text": REPLY, "characters": len(REPLY), "ssml_characters": len(ssml),
            "audio_seconds": round((len(r.content) - 44) / 48000, 2), "file": out.name}


# ---------------------------------------------------------------- speech as an agent modality: Voice Live
def pcm24k(path, start_s=0.0, seconds=None):
    """The audio as 24 kHz, 16-bit mono PCM (ffmpeg), optionally one stretch of it."""
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start_s:.2f}"] + (["-t", f"{seconds:.2f}"] if seconds else []) + [
        "-i", str(path), "-ac", "1", "-ar", "24000", "-f", "s16le", "-"]
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def traveler_turn(transcript_run, call_id):
    """Start and length of the traveler's first turn: the first phrase run of the second speaker."""
    call = next(c for c in transcript_run["calls"] if c["id"] == call_id)
    first = call["phrases"][0]["speaker"]
    turn = []
    for p in call["phrases"]:
        if p["speaker"] != first:
            turn.append(p)
        elif turn:
            break
    start = turn[0]["offset_ms"] / 1000
    end = (turn[-1]["offset_ms"] + turn[-1]["duration_ms"]) / 1000
    return start, end - start, " ".join(p["text"] for p in turn)


async def voice_turn(audio, instructions, model=VOICE_MODEL, voice=AGENT_VOICE, phrases=None, text_only=False):
    """One Voice Live turn: send the audio, ask for a response, collect what came back."""
    from azure.ai.voicelive.aio import connect
    from azure.identity.aio import DefaultAzureCredential
    session = {"instructions": instructions, "modalities": ["text"] if text_only else ["text", "audio"],
               "input_audio_format": "pcm16", "turn_detection": None,
               "input_audio_transcription": {"model": "azure-speech", "language": "en-US",
                                             **({"phrase_list": phrases} if phrases else {})}}
    if not text_only:
        session.update({"voice": {"name": voice, "type": "azure-standard"}, "output_audio_format": "pcm16"})
    got = {"heard": "", "said": "", "text": "", "audio": bytearray(), "usage": None, "events": []}
    start = time.perf_counter()
    first_audio = None
    async with DefaultAzureCredential() as cred, connect(endpoint=l81.tools_endpoint().replace(
            "cognitiveservices.azure.com", "services.ai.azure.com"), credential=cred, model=model,
            api_version=VOICE_LIVE_API) as conn:
        await conn.session.update(session=session)
        for i in range(0, len(audio), 48000):          # one second of audio per message
            await conn.input_audio_buffer.append(audio=base64.b64encode(audio[i:i + 48000]).decode())
        await conn.input_audio_buffer.commit()
        await conn.response.create()
        async for ev in conn:
            t = ev.type
            got["events"].append(t)
            if t == "conversation.item.input_audio_transcription.completed":
                got["heard"] = ev.transcript
            elif t == "response.audio_transcript.delta":
                got["said"] += ev.delta
            elif t == "response.text.delta":
                got["text"] += ev.delta
            elif t == "response.audio.delta":
                first_audio = first_audio or time.perf_counter()
                got["audio"] += ev.delta if isinstance(ev.delta, (bytes, bytearray)) else base64.b64decode(ev.delta)
            elif t == "response.done":
                u = ev.response.usage
                got["usage"] = u.as_dict() if hasattr(u, "as_dict") else dict(u) if u else None
                got["status"] = ev.response.status
                break
            elif t == "error":
                raise RuntimeError(str(ev.error))
        if not got["heard"]:                            # the transcription event can land after the response
            try:
                ev = await asyncio.wait_for(conn.recv(), timeout=5)
                if ev.type == "conversation.item.input_audio_transcription.completed":
                    got["heard"] = ev.transcript
            except Exception:  # noqa: BLE001
                pass
    got["seconds_to_first_audio"] = round(first_audio - start, 2) if first_audio else None
    return got


def run_voice(transcript_path):
    run = json.loads(Path(transcript_path).read_text(encoding="utf-8"))
    call = next(c for c in manifest() if c["id"] == CALL_FOR_VOICE)
    start, length, words = traveler_turn(run, CALL_FOR_VOICE)
    audio = pcm24k(MEDIA / call["file"], start, length)
    got = asyncio.run(voice_turn(audio, AGENT_INSTRUCTIONS, phrases=airline_terms()))
    out = HERE / "voice_live_reply.wav"
    import wave
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(bytes(got["audio"]))
    return {"kind": "voice", "api_version": VOICE_LIVE_API, "model": VOICE_MODEL, "voice": AGENT_VOICE,
            "call": CALL_FOR_VOICE, "sha256": call["sha256"], "turn_start_s": round(start, 2),
            "turn_seconds": round(length, 2), "turn_transcript": words, "heard": got["heard"], "said": got["said"],
            "reply_audio_seconds": round(len(got["audio"]) / 48000, 2), "status": got.get("status"),
            "usage": got["usage"], "event_types": sorted(set(got["events"])), "file": out.name}


# ---------------------------------------------------------------- checks on a transcript (no Azure call)
CODE = re.compile(r"\b[A-Z0-9]{6}\b")         # a booking reference: six capital letters or digits


def words(text):
    return re.sub(r"[^a-z0-9' ]", " ", text.lower().replace("’", "'").replace("-", "")).split()


def words_changed(run_a, run_b):
    """Words that differ between two runs of the same calls (the phrase list's effect)."""
    import difflib
    n = 0
    for a, b in zip(run_a["calls"], run_b["calls"]):
        assert a["id"] == b["id"]
        sm = difflib.SequenceMatcher(None, words(a["text"]), words(b["text"]), autojunk=False)
        n += sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal")
    return n


def terms_heard(run, terms):
    """How often each airline term appears in the transcripts (case-insensitive)."""
    return {t: sum(c["text"].lower().count(t.lower()) for c in run["calls"]) for t in terms}


def booking_references(run):
    """Each call's booking reference as heard, checked against the bookings table. No code, or a code that isn't
    there, means the agent asks the traveler to spell it again."""
    from nexa.db import connect
    out = []
    with connect() as con:
        for c in run["calls"]:
            codes = [x for x in CODE.findall(c["text"]) if not x.isdigit()]
            known = [x for x in codes if con.execute("SELECT 1 FROM bookings WHERE pnr = ?", [x]).fetchone()]
            out.append({"id": c["id"], "heard": codes, "in_bookings": known, "ok": len(known) == 1})
    return out


def run_score(base_path, phrases_path):
    base = json.loads(Path(base_path).read_text(encoding="utf-8"))
    ph = json.loads(Path(phrases_path).read_text(encoding="utf-8"))
    terms = ph["phrase_list"]
    refs = booking_references(base)
    return {"kind": "score", "words_changed_by_phrase_list": words_changed(base, ph),
            "terms_heard": {"base": terms_heard(base, terms), "phrase_list": terms_heard(ph, terms)},
            "booking_references": refs, "references_ok": sum(r["ok"] for r in refs), "calls": len(refs)}


def custom():
    """Custom speech, named, not run: the steps from Microsoft Learn (custom-speech-overview,
    how-to-custom-speech-train-model, how-to-custom-speech-deploy-model, voice-live-how-to-customize)."""
    print(json.dumps({
        "what": "custom speech model for Nexa Air's airline terms (Azure Speech in Foundry Tools)",
        "first": "measure the base model: word error rate against a human transcript, and the terms it misses",
        "training_data": "plain text: sentences that use each term, one per line; or structured text",
        "terms": airline_terms(),
        "steps": ["upload a plain-text dataset", "train a model on a base model for en-US",
                  "test it against the base model (word error rate, terms right)",
                  "deploy a custom endpoint (not needed for batch transcription)",
                  "use the endpoint ID: the Speech SDK (real time) or Voice Live's custom_speech",
                  "remove the endpoint when you're done: hosting is billed by the hour"],
        "not_here": "fast transcription takes no custom model: use real-time speech to text or batch transcription",
        "cost": "training per compute hour, endpoint hosting per hour, custom speech to text per audio hour",
        "run_here": False}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["transcribe", "speak", "voice", "score", "custom"])
    ap.add_argument("--phrases", action="store_true", help="transcribe with the airline-terms phrase list")
    ap.add_argument("--transcripts", default=str(HERE / "run_transcribe.json"), help="voice: a saved transcribe run")
    ap.add_argument("--phrase-run", default=str(HERE / "run_transcribe_phrases.json"), help="score: the phrase-list run")
    ap.add_argument("--save")
    a = ap.parse_args()
    if a.what == "custom":
        custom()
        return
    result = {"transcribe": lambda: run_transcribe(a.phrases), "speak": run_speak,
              "voice": lambda: run_voice(a.transcripts),
              "score": lambda: run_score(a.transcripts, a.phrase_run)}[a.what]()
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(json.dumps(result, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
