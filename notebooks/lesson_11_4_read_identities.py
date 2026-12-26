"""Lab 11.4: read the Microsoft Entra agent identity of every agent in your Foundry project.

Run it from the root of your fork, signed in with `az login`. No model call, no cost:

    python notebooks/lesson_11_4_read_identities.py make       # two small test agents, never called
    python notebooks/lesson_11_4_read_identities.py read       # every agent of the project, with its identity and blueprint
    python notebooks/lesson_11_4_read_identities.py cleanup    # deletes the two test agents again

Foundry gives each new agent an identity and a blueprint of its own, from the moment it's created. principal_id is the ID that a
role assignment names, client_id the one that a token shows, and status says whether the identity is active or disabled.
"""
import argparse
import os

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

DEPLOYMENT = "gpt-5.4-mini"
AGENTS = {"nexa-identity-status": "You draft flight status updates for Nexa Air.",
          "nexa-identity-policy": "You answer questions about Nexa Air's policies."}


def make(project):
    from azure.ai.projects.models import PromptAgentDefinition
    for name, instructions in AGENTS.items():
        a = project.agents.create_version(agent_name=name, definition=PromptAgentDefinition(
            model=DEPLOYMENT, instructions=instructions), description="Lab 11.4: an agent to read the identity of")
        print("made", a.name, "version", a.version)


def show(title, identity):
    if identity is None:
        print(f"  {title:<10} none: this agent has no identity of its own")
        return
    print(f"  {title:<10} {getattr(identity.status, 'value', identity.status) or 'no status'}")
    print(f"    principal_id {identity.principal_id}\n    client_id    {identity.client_id}")


def read(project):
    agents = [project.agents.get(agent_name=a.name) for a in project.agents.list()]   # the list leaves the identities out
    for a in agents:
        print(a.name)
        show("identity", a.instance_identity)
        show("blueprint", a.blueprint)
    ids = [a.instance_identity.principal_id for a in agents if a.instance_identity]
    print(f"{len(agents)} agents, {len(set(ids))} different identities")


def cleanup(project):
    for name in AGENTS:
        try:
            project.agents.delete(agent_name=name)
            print("deleted", name)
        except Exception as e:  # noqa: BLE001
            print(name, type(e).__name__)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task", choices=["make", "read", "cleanup"])
    task = {"make": make, "read": read, "cleanup": cleanup}[ap.parse_args().task]
    with DefaultAzureCredential() as credential, AIProjectClient(
            endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=credential) as client:
        task(client)
