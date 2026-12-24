"""Lesson 8.3: translate Nexa Air traveler messages and policy lines with Azure Translator and with a language model.

Then compare the ways on what a script can check: codes kept, glossary terms, tokens and cost.

Run it from the root of your fork, after `python generate_data.py`, with your lab set up as in Lab 4.1. Lab 8.3 in
Resources/ goes through it step by step:

    python notebooks/lesson_8_3_translate_messages.py languages                          # no Azure call: every message
    python notebooks/lesson_8_3_translate_messages.py inbound --save run_inbound.json    # storm week, into English
    python notebooks/lesson_8_3_translate_messages.py score run_inbound.json
    python notebooks/lesson_8_3_translate_messages.py lines                              # no Azure call: the policy lines
    python notebooks/lesson_8_3_translate_messages.py outbound --save run_outbound.json  # policy lines, out of English
    python notebooks/lesson_8_3_translate_messages.py score run_outbound.json

inbound: every storm-week message (21 to 27 December 2026) that isn't in English, translated into English three
ways: Translator's neural machine translation (the default model), a prompt to gpt-5.4-mini that you write yourself
(ten messages a call), and, for the first eight messages in each language, Translator with a language model chosen
by deploymentName (your gpt-5.4-mini deployment, API version 2026-06-06; one text a request). outbound: one sentence
from Nexa Air's policy library for each term in the Chief Customer Officer's glossary
(Datasets/documents/engagement/glossary.md), translated into Spanish, French and German the same three ways; the
language-model ways get the glossary (Translator as reference pairs, the prompt as a table).

Checks a script can run: every booking reference and flight number of the source is still in the translation, and,
outbound, the glossary's term in the target language is in the translation of the line that holds the English term.

You sign in with `az login`, no key in the code: the Foundry User role from your setup covers Translator too. The script
loads lesson_8_1_extract_messages.py from the same folder. Translator's language-model choice needs a Foundry resource
and bills the model's tokens on your deployment; the neural model bills characters. The whole lab costs about 22 cents.
"""
import argparse
import glob
import html
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("lesson_8_1", HERE.parent / "Lesson 8.1" / "extract_messages.py")
if not Path(_spec.origin).exists():
    _spec = importlib.util.spec_from_file_location("lesson_8_1", HERE / "lesson_8_1_extract_messages.py")
l81 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(l81)

DEPLOYMENT = "gpt-5.4-mini"
TRANSLATOR_API = "2026-06-06"
LANGS = {"es": "Spanish", "fr": "French", "de": "German"}
INBOUND = """
SELECT m.message_id, m.language, m.text FROM messages m JOIN contacts c USING (contact_id)
WHERE c.started_at >= '2026-12-21' AND c.started_at < '2026-12-28' AND m.language <> 'en'
ORDER BY c.started_at, m.message_id"""
CODES = r"\b(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b|Nexa Air \d+"
NOUN = r"\b(?:a|an|the|your|our|each|any|no)\s+(?:Nexa Air\s+)?{}\b"   # the term used as a noun, as the glossary lists it


def glossary():
    """[{'en': ..., 'es': ..., 'fr': ..., 'de': ...}] from the Chief Customer Officer's glossary."""
    rows = [line.strip().strip("|").split("|") for line in
            open("Datasets/documents/engagement/glossary.md", encoding="utf-8") if line.startswith("| ")]
    head = [c.strip() for c in rows[0]]
    keys = {"English": "en", "Spanish": "es", "French": "fr", "German": "de"}
    return [{keys[h]: c.strip() for h, c in zip(head, r)} for r in rows[1:] if not set(r[0]) <= set("-| ")]


def policy_lines():
    """For each glossary term (not the brand names), the first full sentence in the policy library that uses it as a
    noun ("a refund", "your booking reference"), so the glossary's noun is the right translation."""
    lines = []
    files = sorted(f for f in glob.glob("Datasets/documents/policy/*.html") if "faq-2025" not in f)
    for g in glossary():
        if g["en"] in ("Nexa Air", "NexaMiles"):
            continue
        for f in files:
            body = re.sub(r"<(script|style|title)[^>]*>.*?</\1>", " ", open(f, encoding="utf-8").read(), flags=re.S)
            paras = [html.unescape(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<p>(.*?)</p>", body, re.S)]
            hit = next((s for p in paras for s in re.split(r"(?<=[.!?])\s+", p.strip())
                        if re.search(NOUN.format(re.escape(g["en"])), s, re.I) and s[:1].isupper()
                        and s.endswith(".") and 40 <= len(s) <= 240), None)
            if hit:
                lines.append({"term": g["en"], "source": Path(f).stem, "text": hit})
                break
    return lines


def inbound_rows():
    with connect() as con:
        return con.sql(INBOUND).fetchall()


# ---------------------------------------------------------------- Azure Translator (Foundry Tools)
def translator(tools, items, target, deployment=None, pairs=None):
    """items: [(id, text, source language or None)] → {id: {text, detected, usage}}.

    The neural model takes up to 1,000 texts a request. With a language model (deploymentName), Translator calls your
    deployment once per text, so a low-quota deployment throttles a batch: send one text a request, a few seconds
    apart, and retry a text that comes back with an error (HTTP 429 from the model, or the request's time budget)."""
    out = {}
    step = 1 if deployment else 1000
    for i in range(0, len(items), step):
        chunk = items[i:i + step]
        inputs = []
        for _, text, lang in chunk:
            tg = {"language": target}
            if deployment:
                tg.update({"deploymentName": deployment, "allowFallback": False})
                if pairs:
                    tg["referenceTextPairs"] = pairs(text)
            inputs.append({"text": text, "targets": [tg], **({"language": lang} if lang else {})})
        for attempt in range(8):
            r = tools.call("POST", f"/translator/text/translate?api-version={TRANSLATOR_API}", json={"inputs": inputs})
            values = r.json()["value"]
            if all("text" in v["translations"][0] for v in values):
                break
            time.sleep(15 * (attempt + 1))                   # the model was throttled: wait, then ask again
        else:
            raise RuntimeError(f"Translator kept failing: {values}")
        for (item_id, _, _), v in zip(chunk, values):
            tr = v["translations"][0]
            out[item_id] = {"text": tr["text"], "detected": v.get("detectedLanguage", {}).get("language"),
                            "usage": {k: tr[k] for k in ("sourceCharacters", "instructionTokens", "sourceTokens",
                                                         "responseTokens", "targetTokens") if k in tr}}
        if deployment:
            time.sleep(6)                                    # about ten texts a minute: inside a small quota
            print("translator", deployment, item_id, flush=True)
    return out


# ---------------------------------------------------------------- a language model, your own prompt
LIST_SCHEMA = {"type": "object", "properties": {"translations": {"type": "array", "items": {
    "type": "object", "properties": {"id": {"type": "string"}, "translation": {"type": "string"}},
    "required": ["id", "translation"], "additionalProperties": False}}},
    "required": ["translations"], "additionalProperties": False}


def prompt_translate(oc, items, target_name, glossary_table=None):
    """items: [(id, text)] → {id: translation}, ten per call, as strict JSON."""
    instructions = (f"Translate each message for Nexa Air's customer service team into {target_name}. Keep booking "
                    "references, flight numbers, names, dates and amounts exactly as written. Return every id.")
    if glossary_table:
        instructions += f"\nAlways use these glossary terms:\n{glossary_table}"
    out, usage = {}, {"input_tokens": 0, "output_tokens": 0}
    for i in range(0, len(items), 10):
        batch = items[i:i + 10]
        r = oc.responses.create(
            model=DEPLOYMENT, instructions=instructions, reasoning={"effort": "none"},
            input=json.dumps([{"id": k, "text": t} for k, t in batch], ensure_ascii=False),
            text={"format": {"type": "json_schema", "name": "translations", "strict": True, "schema": LIST_SCHEMA}})
        out.update({x["id"]: x["translation"] for x in json.loads(r.output_text)["translations"]})
        u = l81.usage(r)
        usage["input_tokens"] += u["input_tokens"]
        usage["output_tokens"] += u["output_tokens"]
        print(target_name, i, flush=True)
    return out, usage


def run_inbound():
    tools, oc = l81.Tools(), l81.project_client().get_openai_client().with_options(max_retries=8)
    rows = inbound_rows()
    nmt = translator(tools, [(m, t, None) for m, _, t in rows], "en")              # detect the language too
    first8, seen = [], {}
    for m, lang, t in rows:                                  # the language-model way: the first eight per language
        seen[lang] = seen.get(lang, 0) + 1
        if seen[lang] <= 8:
            first8.append((m, t, lang))
    llm_tr = translator(tools, first8, "en", deployment=DEPLOYMENT)
    own, usage = prompt_translate(oc, [(m, t) for m, _, t in rows], "English")
    return {"kind": "inbound", "deployment": DEPLOYMENT, "api_version": TRANSLATOR_API,
            "calls": [{"message_id": m, "language": lang, "text": t, "nmt": nmt[m], "translator_llm": llm_tr.get(m),
                       "prompt": own.get(m)} for m, lang, t in rows], "prompt_usage": usage}


def run_outbound():
    tools, oc = l81.Tools(), l81.project_client().get_openai_client().with_options(max_retries=8)
    lines, gl = policy_lines(), glossary()
    items = [(f"L{i + 1:02d}", x["text"]) for i, x in enumerate(lines)]
    out = {"kind": "outbound", "deployment": DEPLOYMENT, "api_version": TRANSLATOR_API, "lines": lines,
           "glossary": gl, "results": {}, "prompt_usage": {}}
    for lang, name in LANGS.items():
        def pairs(text, lang=lang):
            return [{"source": g["en"], "target": g[lang]} for g in gl
                    if re.search(rf"\b{re.escape(g['en'])}\b", text, re.I)][:5]
        table = "\n".join(f"{g['en']} = {g[lang]}" for g in gl)
        nmt = translator(tools, [(k, t, "en") for k, t in items], lang)
        llm_tr = translator(tools, [(k, t, "en") for k, t in items], lang, deployment=DEPLOYMENT, pairs=pairs)
        own, usage = prompt_translate(oc, items, name, glossary_table=table)
        out["results"][lang] = {k: {"nmt": nmt[k], "translator_llm": llm_tr[k], "prompt": own.get(k)} for k, _ in items}
        out["prompt_usage"][lang] = usage
    return out


# ---------------------------------------------------------------- checks
def codes_kept(src, dst, exact=False):
    """(codes in the source, codes still in the translation). A booking reference must come back character for
    character. A flight number counts when its number still follows "Nexa Air", with or without a word between:
    English says "Nexa Air flight 677" where Spanish says "vuelo Nexa Air 677". exact=True is the first version of
    this check, which wanted "Nexa Air 677" as written and flagged every one of those as lost."""
    dst = dst or ""
    want = re.findall(CODES, src)
    if exact:
        return len(want), sum(w in dst for w in want)
    kept = 0
    for w in want:
        num = re.fullmatch(r"Nexa Air (\d+)", w)
        kept += bool(re.search(rf"Nexa Air (?:\w+ )?{num.group(1)}\b", dst)) if num else w in dst
    return len(want), kept


def term_used(term, text):
    """Is the glossary term in the text? Word endings may change (German says "jedes aufgegebene Gepäck" for the
    glossary's "aufgegebenes Gepäck"), the words themselves may not: "Reisegutschrift" isn't "Reiseguthaben"."""
    words = [re.escape(w[:-2]) + r"\w{0,3}" if len(w) > 4 else re.escape(w) for w in term.split()]
    return re.search(r"\b" + r"\s+".join(words) + r"\b", text or "", re.I) is not None


def score(path):
    run = json.loads(open(path, encoding="utf-8").read())
    ways = ("nmt", "translator_llm", "prompt")
    if run["kind"] == "inbound":
        rows = {m: (lang, t) for m, lang, t in inbound_rows()}
        s = {"messages": len(run["calls"]), "by_language": {}, "codes": 0, "detected_ok": 0, "characters": 0,
             "nmt_codes_kept": 0, "prompt_codes_kept": 0, "nmt_codes_kept_exact": 0, "prompt_codes_kept_exact": 0,
             "subset": 0, "subset_codes": 0, **{f"subset_{w}_codes_kept": 0 for w in ways},
             **{f"subset_{w}_codes_kept_exact": 0 for w in ways}}
        for c in run["calls"]:
            assert rows[c["message_id"]] == (c["language"], c["text"]), c["message_id"]
            s["by_language"][c["language"]] = s["by_language"].get(c["language"], 0) + 1
            s["detected_ok"] += c["nmt"]["detected"] == c["language"]
            s["characters"] += c["nmt"]["usage"]["sourceCharacters"]
            n = codes_kept(c["text"], "")[0]
            s["codes"] += n
            for w in ("nmt", "prompt"):
                text = c[w]["text"] if isinstance(c[w], dict) else c[w]
                s[f"{w}_codes_kept"] += codes_kept(c["text"], text)[1]
                s[f"{w}_codes_kept_exact"] += codes_kept(c["text"], text, exact=True)[1]
            if c["translator_llm"]:                          # the first eight per language: all three ways
                s["subset"] += 1
                s["subset_codes"] += n
                for w in ways:
                    text = c[w]["text"] if isinstance(c[w], dict) else c[w]
                    s[f"subset_{w}_codes_kept"] += codes_kept(c["text"], text)[1]
                    s[f"subset_{w}_codes_kept_exact"] += codes_kept(c["text"], text, exact=True)[1]
        u = [c["translator_llm"]["usage"] for c in run["calls"] if c["translator_llm"]]
        s["translator_llm_tokens"] = sum(x.get(k, 0) for x in u for k in ("instructionTokens", "sourceTokens",
                                                                       "responseTokens", "targetTokens"))
        s["prompt_tokens"] = run["prompt_usage"]
        return s
    assert run["lines"] == policy_lines() and run["glossary"] == glossary()
    by_term = {x["term"]: f"L{i + 1:02d}" for i, x in enumerate(run["lines"])}
    s = {"lines": len(run["lines"]), "translations": 0, **{f"{w}_terms_ok": 0 for w in ways},
         **{f"{w}_terms_exact": 0 for w in ways}, "misses": {}, "characters": {}, "translator_llm_tokens": {}}
    for lang in LANGS:
        for g in run["glossary"]:
            if g["en"] not in by_term:
                continue
            k = by_term[g["en"]]
            s["translations"] += 1
            for w in ways:
                r = run["results"][lang][k][w]
                text = r["text"] if isinstance(r, dict) else r
                ok = term_used(g[lang], text)
                s[f"{w}_terms_ok"] += ok
                s[f"{w}_terms_exact"] += g[lang].lower() in (text or "").lower()
                if not ok:
                    s["misses"].setdefault(w, []).append(f"{lang}:{g['en']}")
        res = run["results"][lang].values()
        s["characters"][lang] = sum(x["nmt"]["usage"]["sourceCharacters"] for x in res)
        s["translator_llm_tokens"][lang] = {
            "input": sum(x["translator_llm"]["usage"].get(t, 0) for x in res for t in ("instructionTokens",
                                                                                      "sourceTokens")),
            "output": sum(x["translator_llm"]["usage"].get(t, 0) for x in res for t in ("responseTokens",
                                                                                       "targetTokens"))}
    s["prompt_tokens"] = run["prompt_usage"]
    return s


def languages():
    with connect() as con:
        rows = con.sql("SELECT language, count(*) FROM messages GROUP BY language ORDER BY 2 DESC").fetchall()
    total = sum(n for _, n in rows)
    return {"messages": total, "shares": {lang: round(n / total, 4) for lang, n in rows}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["languages", "lines", "inbound", "outbound", "score"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--save")
    a = ap.parse_args()
    if a.what in ("languages", "lines"):
        print(json.dumps(languages() if a.what == "languages" else policy_lines(), indent=1, ensure_ascii=False))
        return
    if a.what == "score":
        for f in a.files:
            print(f, json.dumps(score(f), ensure_ascii=False))
        return
    result = {"inbound": run_inbound, "outbound": run_outbound}[a.what]()
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(json.dumps(result, ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
