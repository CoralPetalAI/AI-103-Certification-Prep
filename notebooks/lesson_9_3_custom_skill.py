"""Lesson 9.3: a custom skill for a rule of our own: which piece of Nexa Air equipment each maintenance document covers.

Nexa Air's documents name it on one line ("Applies to: galley carts."). The skill reads that line, from the PDF text or
from the text that OCR recovered, and returns it as `equipment`.

The skill follows the Custom Web API contract, so any HTTPS endpoint the search service can reach can host it: an
Azure Function, a container app or a web app. `serve` runs the same route on your computer. `run` sends the skill
the request an indexer would send (records of `recordId` and `data`), checks the response against the contract,
and merges the answers into the chunk index of lesson_9_3_skillset.py. With a public endpoint, you add WEBAPI_SKILL to
the OCR and text skillsets instead, and the indexers call it themselves.

    python notebooks/lesson_9_3_custom_skill.py serve                       # http://127.0.0.1:7071/api/equipment
    python notebooks/lesson_9_3_custom_skill.py run --save custom_skill_run.json

`run` starts the route itself, so you don't need `serve` for it. It reads the variables of lesson_9_3_skillset.py. Lab
9.3 in Resources/ goes through it step by step.
"""
import argparse
import json
import re
import threading
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests

import lesson_9_3_skillset as ss

# ---- contract: in, {"values": [{"recordId", "data": {"text"}}]}; out, the same recordIds with data, errors, warnings
APPLIES_TO = re.compile(r"Applies to:\s*([^.\n]+)\.", re.IGNORECASE)


def equipment(text):
    found = APPLIES_TO.search(text or "")
    return [" ".join(found.group(1).split()).lower()] if found else []


def enrich(request):
    out = []
    for record in request["values"]:
        found = equipment(record["data"].get("text"))
        out.append({"recordId": record["recordId"], "data": {"equipment": found}, "errors": None,
                    "warnings": None if found else [{"message": "No 'Applies to' line in this document."}]})
    return {"values": out}


# ---- the skill as the indexer would call it (add it to both skillsets, and map /document/equipment in PROJECTIONS).
# This input is for the OCR skillset. In the text skillset, use "/document/content": nothing makes merged_content there
WEBAPI_SKILL = {"@odata.type": "#Microsoft.Skills.Custom.WebApiSkill", "name": "nexa-equipment",
                "description": "The Nexa Air equipment a maintenance document covers",
                "uri": "https://<your-endpoint>/api/equipment", "httpMethod": "POST",
                "timeout": "PT30S", "batchSize": 10, "context": "/document",
                "inputs": [{"name": "text", "source": "/document/merged_content"}],
                "outputs": [{"name": "equipment", "targetName": "equipment"}]}
EQUIPMENT_MAPPING = {"name": "equipment", "source": "/document/equipment"}


# ---- route: one POST endpoint, JSON in and JSON out (an Azure Function's HTTP trigger does the same)
class Route(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/api/equipment":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        reply = json.dumps(enrich(body)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args):
        pass


def serve(port=7071, background=False):
    server = HTTPServer(("127.0.0.1", port), Route)
    if background:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
    server.serve_forever()


def check_contract(request, response):
    sent = {r["recordId"] for r in request["values"]}
    got = [r["recordId"] for r in response["values"]]
    assert len(got) == len(sent) and set(got) == sent, "one answer per record, same recordIds"
    assert all({"recordId", "data", "errors", "warnings"} <= set(r) for r in response["values"])


def run(save=None, question="daily check", pick="galley ovens"):
    server, url = serve(background=True), "http://127.0.0.1:7071/api/equipment"
    by_doc = defaultdict(list)
    for c in ss.chunks():                                         # ordered by chunk_id: the pages in order
        by_doc[c["title"]].append(c)
    titles = sorted(by_doc)
    batch = WEBAPI_SKILL["batchSize"]
    answers, first = {}, None
    for i in range(0, len(titles), batch):
        request = {"values": [{"recordId": str(n), "data": {"text": " ".join(c["chunk"] for c in by_doc[t])}}
                              for n, t in enumerate(titles[i:i + batch], start=i)]}
        r = requests.post(url, json=request)
        assert r.headers["Content-Type"] == "application/json"
        check_contract(request, r.json())
        first = first or {"request": {"values": [dict(request["values"][0],
                                                      data={"text": request["values"][0]["data"]["text"][:160]})]},
                          "response": {"values": r.json()["values"][:1]}}
        for rec in r.json()["values"]:
            answers[titles[int(rec["recordId"])]] = rec
    server.shutdown()
    merge = [{"@search.action": "merge", "chunk_id": c["chunk_id"], "equipment": answers[t]["data"]["equipment"]}
             for t in titles for c in by_doc[t]]
    ss.call("POST", f"/indexes/{ss.NAMES['index']}/docs/index", {"value": merge})
    terms = sorted({e for a in answers.values() for e in a["data"]["equipment"]})
    ask = lambda flt=None: ss.call("POST", f"/indexes/{ss.NAMES['index']}/docs/search",
                                   dict({"search": question, "select": "title,equipment", "top": 5},
                                        **({"filter": flt} if flt else {})))["value"]
    flt = f"equipment/any(e: e eq '{pick}')"
    import time
    time.sleep(3)
    out = {"records": len(titles), "batches": -(-len(titles) // batch), "batch_size": batch,
           "with_equipment": sum(bool(a["data"]["equipment"]) for a in answers.values()),
           "warnings": sum(bool(a["warnings"]) for a in answers.values()),
           "chunks_merged": len(merge), "distinct_equipment": len(terms), "equipment_terms": terms,
           "scanned_with_equipment": sum(bool(answers[t]["data"]["equipment"]) for t in titles if t.endswith(".png")),
           "by_document": {t: answers[t]["data"]["equipment"] for t in titles}, "first_exchange": first,
           "question": question, "filter": flt,
           "unfiltered_top5": [[d["title"], d.get("equipment")] for d in ask()],
           "filtered_top5": [[d["title"], d.get("equipment")] for d in ask(flt)],
           "facets": ss.call("POST", f"/indexes/{ss.NAMES['index']}/docs/search",
                             {"search": "*", "facets": ["equipment,count:100"], "top": 0})["@search.facets"]}
    print(json.dumps({k: out[k] for k in ("records", "batches", "with_equipment", "warnings", "chunks_merged",
                                          "distinct_equipment", "scanned_with_equipment", "unfiltered_top5",
                                          "filtered_top5")}, indent=1))
    if save:
        Path(save).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["serve", "run"])
    ap.add_argument("--question", default="daily check")
    ap.add_argument("--equipment", default="galley ovens")
    ap.add_argument("--save")
    a = ap.parse_args()
    serve() if a.step == "serve" else run(a.save, a.question, a.equipment)
