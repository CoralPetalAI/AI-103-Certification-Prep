"""Lesson 10.4: read your own Foundry resource's security settings with the Azure CLI. Read only.

It reads, and changes nothing: local authentication, public network access, the trusted Azure services setting,
private endpoints, and the role assignments that reach the resource (inherited ones included). If you have a Key Vault,
name it in AZ_KV and it reads that too: whether it uses Azure role-based access control, its network and its roles. It
never reads a key or a secret. Principals are shown as labels (you, your project's identity, the resource's own
identity), never by name or email.

Sign in with `az login` first, and set three variables: AZ_RG (rg-ai103-lab), AZ_FOUNDRY (the name that setup printed)
and AZ_PROJECT (nexa-air-lab). Lab 10.4 in Resources/ shows how, on Windows, Mac and Linux.

    python notebooks/lesson_10_4_own_resource.py read

`--save <file>` writes the answer into a JSON file, too. This script creates nothing; the lab still ends with cleanup, as
every lab does.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

NEEDED = ("AZ_RG", "AZ_FOUNDRY", "AZ_PROJECT")    # from Lesson 1.4's setup, whose lab has no Key Vault: AZ_KV is optional


def az(*args):
    exe = shutil.which("az")
    if not exe:
        sys.exit("The Azure CLI isn't installed: see the setup guide (Lesson 1.4).")
    res = subprocess.run([exe, *args, "-o", "json"], capture_output=True, text=True)
    if res.returncode:
        sys.exit(f"az {' '.join(args[:3])} failed:\n{res.stderr.strip()}")
    return json.loads(res.stdout) if res.stdout.strip() else None


def level(scope, sub_id):
    parts = scope.strip("/").split("/")
    if "managementGroups" in parts:                    # inherited from above the subscription, in a company tenant
        return "management group"
    if "agents" in parts:
        return "agent"
    if "projects" in parts:
        return "project"
    if "providers" in parts:
        return "resource"
    return "resource group" if "resourceGroups" in parts else ("subscription" if sub_id in scope else "other")


def roles(resource_id, labels, sub_id):
    """Assignments at the resource and above it (--include-inherited), plus any below it (projects, agents)."""
    seen, rows = set(), []
    above = az("role", "assignment", "list", "--scope", resource_id, "--include-inherited")
    below = [r for r in az("role", "assignment", "list", "--all") if r["scope"].startswith(resource_id + "/")]
    for r in above + below:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        rows.append({"role": r["roleDefinitionName"], "who": labels.get(r["principalId"], r["principalType"]),
                     "principalType": r["principalType"], "level": level(r["scope"], sub_id)})
    order = ["agent", "project", "resource", "resource group", "subscription", "management group", "other"]
    return sorted(rows, key=lambda x: (order.index(x["level"]), x["role"], x["who"]))


def read():
    rg, name, project = (os.environ[k] for k in NEEDED)
    kv = os.environ.get("AZ_KV")
    sub_id = az("account", "show", "--query", "id")
    acct = az("cognitiveservices", "account", "show", "-g", rg, "-n", name)
    proj = az("cognitiveservices", "account", "project", "show", "-g", rg, "-n", name, "--project-name", project)
    vault = az("keyvault", "show", "-g", rg, "-n", kv) if kv else None
    me = az("ad", "signed-in-user", "show", "--query", "id")
    labels = {me: "you (signed-in user)",
              (proj.get("identity") or {}).get("principalId"): f"project {project} (managed identity)",
              (acct.get("identity") or {}).get("principalId"): "Foundry resource (managed identity)"}
    p, v = acct["properties"], vault["properties"] if vault else {}
    return {
        "read_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "foundry": {"kind": acct["kind"], "disableLocalAuth": p.get("disableLocalAuth"),
                    "publicNetworkAccess": p.get("publicNetworkAccess"),
                    "networkAclsDefaultAction": (p.get("networkAcls") or {}).get("defaultAction"),
                    "networkAclsBypass": (p.get("networkAcls") or {}).get("bypass"),  # trusted services: AzureServices/None
                    "privateEndpoints": len(p.get("privateEndpointConnections") or []),
                    "identity": (acct.get("identity") or {}).get("type")},
        "foundry_roles": roles(acct["id"], labels, sub_id),
        "key_vault": {"enableRbacAuthorization": v.get("enableRbacAuthorization"),
                      "publicNetworkAccess": v.get("publicNetworkAccess"),
                      "privateEndpoints": len(v.get("privateEndpointConnections") or [])}
        if vault else "none (set AZ_KV to read one)",
        "key_vault_roles": roles(vault["id"], labels, sub_id) if vault else []}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["read"])
    ap.add_argument("--save")
    a = ap.parse_args()
    missing = [k for k in NEEDED if not os.environ.get(k)]
    if missing:
        sys.exit(f"set {', '.join(missing)} first: see the top of this file")
    out = read()
    print(json.dumps(out, indent=1))
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
