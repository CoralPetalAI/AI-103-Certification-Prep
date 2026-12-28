"""Lesson 4.6: what the Foundry SDK for Python gives your app, read from your own project.

Run it from the root of your fork, with your project's endpoint in the environment variable FOUNDRY_PROJECT_ENDPOINT
(Lesson 4.1) and an Application Insights connection in the project (Lab 4.6 shows you how to make one):

    python notebooks/lesson_4_6_sdk_tour.py --save sdk_tour.json

It lists the project client's operation groups, the model deployments and the connections, and reads the default
Application Insights connection the way an app would: by its type, through the project, with the app's own keyless
identity. The connection string stays in the project; the script prints only whether it got one. Read only: it changes
nothing. Lab 4.6 in Resources/ walks you through it.
"""
import argparse
import json
import os

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ConnectionType
from azure.identity import DefaultAzureCredential


def tour(project):
    not_groups = ("close", "send_request", "beta", "get_openai_client")  # methods, and the preview client
    groups = sorted(m for m in dir(project) if not m.startswith("_") and m not in not_groups)
    deployments = [{"name": d.name, "model": d.model_name, "version": d.model_version, "sku": d.sku.name}
                   for d in project.deployments.list()]
    connections = [{"name": c.name, "type": str(c.type.value if hasattr(c.type, "value") else c.type),
                    "is_default": c.is_default} for c in project.connections.list()]
    default = project.connections.get_default(ConnectionType.APPLICATION_INSIGHTS)
    secret = project.telemetry.get_application_insights_connection_string()
    return {"operation_groups": groups, "deployments": deployments, "connections": connections,
            "connection_types": [t.value for t in ConnectionType],
            "app_insights": {"name": default.name, "credential_kind": type(default.credentials).__name__,
                             "connection_string_received": secret.startswith("InstrumentationKey=")}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save")
    a = ap.parse_args()
    with DefaultAzureCredential() as cred, AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                          credential=cred) as project:
        run = tour(project)
    print("operation groups:", ", ".join(run["operation_groups"]))
    for d in run["deployments"]:
        print(f"deployment {d['name']}: {d['model']} {d['version']}, {d['sku']}")
    for c in run["connections"]:
        print(f"connection {c['name']}: {c['type']}" + (" (default)" if c["is_default"] else ""))
    print(f"Application Insights connection string received: {run['app_insights']['connection_string_received']}")
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(run, f, indent=1)
            f.write("\n")


if __name__ == "__main__":
    main()
