"""Lesson 4.1: connect an app to your Foundry project and make a first call, two ways.

Run it from the root of your fork, after `python generate_data.py` and Lesson 1.4's setup, with gpt-5.4-mini deployed and
your project's endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT:

    python notebooks/lesson_4_1_first_call.py --client sdk
    python notebooks/lesson_4_1_first_call.py --client openai
    python notebooks/lesson_4_1_first_call.py --errors

--client sdk uses the Foundry SDK (azure-ai-projects): AIProjectClient, then get_openai_client(). --client openai uses
the OpenAI library on its own, pointed at the project's /openai/v1 route with a token provider. Both are keyless:
DefaultAzureCredential uses your `az login` on your laptop and a managed identity in Azure, and the Foundry User role
on the project lets it call the model (Lesson 1.4). --errors makes two calls that fail on purpose, so you know the
two messages you'll meet most: a wrong deployment name and a token for the wrong audience. They fail before any
model runs, so they cost nothing; one first call on gpt-5.4-mini costs a fraction of a cent. Lab 4.1 in Resources/
walks you through it.
"""
import argparse
import json
import os
import sys
import time

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

SCOPE = "https://ai.azure.com/.default"  # the token audience Foundry expects
INSTRUCTIONS = "You help Nexa Air advisors. In one sentence, say what this traveler needs."


def traveler_message(message_id):
    with connect() as con:
        return con.sql("SELECT text FROM messages WHERE message_id = ?", params=[message_id]).fetchone()[0]


def first_call(client, deployment, text):
    start = time.perf_counter()
    response = client.responses.create(
        model=deployment,  # the deployment name in your project, not the model's catalog name
        instructions=INSTRUCTIONS,
        input=text,
        reasoning={"effort": "none"},  # a one-sentence summary isn't a puzzle
    )
    seconds = round(time.perf_counter() - start, 2)
    return {"answer": response.output_text, "model": response.model, "status": response.status,
            "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens,
            "seconds": seconds}


def with_sdk(endpoint, deployment, text):
    with DefaultAzureCredential() as credential, AIProjectClient(endpoint=endpoint, credential=credential) as project:
        return first_call(project.get_openai_client(), deployment, text)


def with_openai(endpoint, deployment, text):
    credential = DefaultAzureCredential()
    client = OpenAI(base_url=endpoint.rstrip("/") + "/openai/v1",  # the v1 route: no api-version to pass
                    api_key=get_bearer_token_provider(credential, SCOPE))  # a fresh token when the last one runs out
    return first_call(client, deployment, text)


def errors(endpoint, text):
    out = []
    credential = DefaultAzureCredential()
    base_url = endpoint.rstrip("/") + "/openai/v1"
    checks = [("wrong deployment name", get_bearer_token_provider(credential, SCOPE), "gpt-5.4-mni"),
              ("token for the wrong audience",
               get_bearer_token_provider(credential, "https://management.azure.com/.default"), "gpt-5.4-mini")]
    for label, token, deployment in checks:
        try:
            OpenAI(base_url=base_url, api_key=token).responses.create(model=deployment, input=text)
            out.append({"check": label, "status": "no error"})
        except Exception as e:  # noqa: BLE001 - print what the service says
            out.append({"check": label, "status": getattr(e, "status_code", None), "error": type(e).__name__})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--client", choices=["sdk", "openai"], default="sdk")
    ap.add_argument("--deployment", default="gpt-5.4-mini")
    ap.add_argument("--message", default="MSG022926", help="a traveler message from the storm's second day")
    ap.add_argument("--errors", action="store_true", help="make the two failing calls instead")
    ap.add_argument("--save", help="write the run as JSON")
    a = ap.parse_args()
    endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
    text = traveler_message(a.message)
    print(f"Traveler: {text}")
    if a.errors:
        run = {"message_id": a.message, "errors": errors(endpoint, text)}
        for e in run["errors"]:
            print(f"{e['check']}: {e['status']} {e.get('error', '')}")
    else:
        result = (with_sdk if a.client == "sdk" else with_openai)(endpoint, a.deployment, text)
        run = {"client": a.client, "deployment": a.deployment, "message_id": a.message, **result}
        print(f"Answer: {result['answer']}")
        print(f"Model: {result['model']} · status: {result['status']} · tokens: {result['input_tokens']} in, "
              f"{result['output_tokens']} out · {result['seconds']} s")
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(run, f, indent=1, ensure_ascii=False)
            f.write("\n")


if __name__ == "__main__":
    main()
