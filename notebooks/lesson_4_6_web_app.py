"""Lesson 4.6: Module 4's generative workflows wired into a small Nexa Air web app (FastAPI).

Run it from the root of your fork, after `python generate_data.py`, with gpt-5.4-mini deployed and an Application
Insights connection in your project (Lab 4.6 shows you how to make one). It reads these environment variables:

    FOUNDRY_PROJECT_ENDPOINT   your project's endpoint (Lesson 4.1)
    SEARCH_ENDPOINT            optional, for /policy: the search service of Lesson 4.3, with its index
    ANSWERS_CONNECTION         optional: the name of a project connection to Blob storage, to keep a copy of every answer

Start it, then call it from a second terminal window:

    uvicorn notebooks.lesson_4_6_web_app:app --port 8040
    curl -s localhost:8040/health
    curl -s -X POST localhost:8040/rebooking -H "Content-Type: application/json" -d '{"question": "Booking X2CJLY, last name Hill. My flight today was canceled. What is the soonest you can get me to Columbus?"}'
    curl -s -X POST localhost:8040/policy -H "Content-Type: application/json" -d '{"question": "Is the first checked bag free on a Main fare to Paris?"}'

One project client is made when the app starts and shared by every request (keyless: your az login on the laptop,
through DefaultAzureCredential; once the app runs in Azure, swap in ManagedIdentityCredential, as Microsoft Learn
advises for deployed apps, so no other credential is picked up by surprise; either identity needs the Foundry User
role). /rebooking runs the Lesson 4.4 flow, /policy the Lesson 4.3 retrieval app; /policy answers 503 until a search
endpoint is set. The app's Application Insights connection string comes from the project's connection at start-up,
so it's never copied into the code or its settings. With ANSWERS_CONNECTION set, every answer is also saved as a JSON
blob in the connection's container: the connection says where the storage is, and the app's own identity needs Storage
Blob Data Contributor on it. The reply then carries the copy's name (kept_as).
Lab 4.6 in Resources/ walks you through it, on Windows too.
"""
import importlib.util
import json
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ConnectionType
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent


def _load(name, *candidates):
    path = next(p for p in candidates if p.exists())
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


flow = _load("rebooking_flow", HERE.parent / "Lesson 4.4" / "rebooking_flow.py", HERE / "lesson_4_4_rebooking_flow.py")
rag = _load("rag_app", HERE.parent / "Lesson 4.3" / "rag_app.py", HERE / "lesson_4_3_rag_app.py")
DEPLOYMENT = os.environ.get("MODEL_DEPLOYMENT", "gpt-5.4-mini")
state = {}


@asynccontextmanager
async def lifespan(app):
    state["credential"] = DefaultAzureCredential()  # in Azure: ManagedIdentityCredential() (Lesson 4.6, In Azure)
    state["project"] = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=state["credential"])
    state["client"] = state["project"].get_openai_client()
    # the project's default Application Insights connection, by type; its connection string is read at
    # start-up and kept in memory only, ready for OpenTelemetry tracing (Lesson 6.3)
    state["telemetry"] = state["project"].connections.get_default(ConnectionType.APPLICATION_INSIGHTS).name
    state["telemetry_connection_string"] = state["project"].telemetry.get_application_insights_connection_string()
    if os.environ.get("ANSWERS_CONNECTION"):  # where: from the project's connection; who may: the app's own role
        blob = state["project"].connections.get(os.environ["ANSWERS_CONNECTION"])
        state["answers"] = BlobServiceClient(blob.target, credential=state["credential"]).get_container_client(
            blob.metadata["ContainerName"])
    yield
    if "answers" in state:
        state["answers"].close()
    state["project"].close()
    state["credential"].close()


app = FastAPI(title="Nexa Air advisor helper", lifespan=lifespan)


class Question(BaseModel):
    question: str


def keep(route, question, result):
    """Save a copy of the answer, with its look-ups or citations, and return the reply with the copy's name."""
    if "answers" not in state:
        return result
    now = datetime.now(timezone.utc)
    name = f"{now:%Y-%m-%d}/{route}-{uuid.uuid4().hex[:8]}.json"
    record = {"saved_utc": now.isoformat(timespec="seconds"), "route": route, "deployment": DEPLOYMENT,
              "question": question, "answer": result}
    state["answers"].upload_blob(name, json.dumps(record, ensure_ascii=False, indent=1))
    return {**result, "kept_as": name}


@app.get("/health")
def health():
    return {"status": "ok", "deployment": DEPLOYMENT,
            "telemetry_connection_found": bool(state.get("telemetry_connection_string")),
            "policy_search": bool(os.environ.get("SEARCH_ENDPOINT"))}


@app.post("/rebooking")
def rebooking(q: Question):
    result = flow.run(state["client"], DEPLOYMENT, q.question, "low")
    return keep("rebooking", q.question, {
        "status": result["status"], "options": result["proposal"]["options"],
        "needs_advisor_approval": result["proposal"]["needs_advisor_approval"],
        "reply": result["proposal"]["reply"], "function_calls": [t["function"] for t in result["trace"]]})


@app.post("/policy")
def policy(q: Question):
    if not os.environ.get("SEARCH_ENDPOINT"):
        raise HTTPException(503, "policy search isn't configured: set SEARCH_ENDPOINT (Lesson 4.3)")
    _, search_client = rag.search_clients()
    a = rag.answer(search_client, state["client"], q.question)
    return keep("policy", q.question, {k: a[k] for k in ("answerable", "answer", "citations", "citations_checked")})
