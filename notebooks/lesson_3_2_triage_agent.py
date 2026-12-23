"""Lesson 3.2: deploy the triage step as a prompt agent in Foundry Agent Service, ask it one question, and clean up.

The calls follow Microsoft Learn's "Quickstart: Create a prompt agent". Run it from the root of your fork, after setup
and with gpt-5.4-mini deployed:

    python notebooks/lesson_3_2_triage_agent.py --endpoint https://<your resource>.services.ai.azure.com/api/projects/<your project>

Keyless: DefaultAzureCredential uses your `az login` (Foundry User role on the project, Lesson 1.4). It creates
version 1 of the agent "nexa-triage" on your gpt-5.4-mini deployment, sends one traveler message, prints the
answer and the agent's version, then cleans up unless you pass --keep: it deletes the whole agent when this run
created it (version 1), or only the version it added when the agent already existed (for example, deployed by the
Lesson 3.3 pipeline). Deleting a version alone leaves the agent in the project. One call on the mini costs a fraction
of a cent. Lab 3.2 in Resources/ walks you through it.
"""
import argparse

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition
from azure.identity import DefaultAzureCredential

INSTRUCTIONS = ("You triage messages from Nexa Air travelers. Reply only with JSON: "
                '{"flight_number": "<the Nexa Air flight number, or null>", "language": "<ISO 639-1 code>"}. '
                "A booking reference is not a flight number.")
MESSAGE = "Mi vuelo Nexa Air 214 fue cancelado. ¿Qué opciones tengo?"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--endpoint", required=True, help="your Foundry project endpoint")
    ap.add_argument("--deployment", default="gpt-5.4-mini", help="the model deployment the agent runs on")
    ap.add_argument("--keep", action="store_true", help="keep the agent instead of cleaning up")
    a = ap.parse_args()
    with DefaultAzureCredential() as cred, AIProjectClient(endpoint=a.endpoint, credential=cred) as project:
        agent = project.agents.create_version(
            agent_name="nexa-triage",
            definition=PromptAgentDefinition(model=a.deployment, instructions=INSTRUCTIONS),
        )
        print(f"Agent {agent.name}, version {agent.version}, on deployment {a.deployment}")
        try:
            with project.get_openai_client(agent_name=agent.name) as client:
                response = client.responses.create(input=MESSAGE)
                print(response.output_text)
                print(f"tokens: {response.usage.input_tokens} in, {response.usage.output_tokens} out")
        finally:
            if not a.keep:
                if agent.version == "1":  # this run created the agent: delete it with all its versions
                    project.agents.delete(agent_name=agent.name)
                    print("Deleted the agent (cleanup).")
                else:  # the agent existed before this run: remove only the version this run added
                    project.agents.delete_version(agent_name=agent.name, agent_version=agent.version)
                    print("Deleted the version this run added (cleanup).")


if __name__ == "__main__":
    main()
