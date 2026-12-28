"""Lesson 10.4: audit Nexa Air's Azure estate export for least privilege, keys and network access.

The export (Datasets/documents/azure_estate.json, 28 May 2027) lists resources, identities, role assignments,
connections and ninety days of activity. This lesson reads those five parts; the agents' tool grants in the same file
are Lesson 11.4's. Nothing here calls Azure. Run it from the root of your fork. Lab 10.4 in Resources/ goes through the
search service and Key Vault:

    python notebooks/lesson_10_4_estate_audit.py load
    python notebooks/lesson_10_4_estate_audit.py agent_scope_cli     # Foundry Agent Consumer: account scope vs agent scope
    python notebooks/lesson_10_4_estate_audit.py roles_vs_activity   # every role assignment against its activity
    python notebooks/lesson_10_4_estate_audit.py unused              # broad roles with zero operations
    python notebooks/lesson_10_4_estate_audit.py fix_plan
    python notebooks/lesson_10_4_estate_audit.py connections         # how each project connection authenticates
    python notebooks/lesson_10_4_estate_audit.py keyless             # the steps for the one key-based connection
    python notebooks/lesson_10_4_estate_audit.py key_vault
    python notebooks/lesson_10_4_estate_audit.py network             # public network access, resource by resource
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

ESTATE = Path("Datasets/documents/azure_estate.json")
PARTS = ("resources", "identities", "role_assignments", "connections", "activity")   # this lesson's filter
BROAD = ("Owner", "Contributor")                     # control-plane roles that can deploy models (Microsoft Learn, Foundry RBAC)
AGENT_CONSUMER = "Foundry Agent Consumer"
AGENT_CONSUMER_ID = "eed3b665-ab3a-47b6-8f48-c9382fb1dad6"  # role definition ID: use it, the role names were renamed
MONITORING = ("Microsoft.Insights/components",)      # Application Insights: closed through an Azure Monitor private link scope


def estate(path=ESTATE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def scope_name(scope):
    """The last part of a scope: a resource, a resource group or a subscription."""
    return scope.rstrip("/").split("/")[-1]


def scope_level(scope):
    parts = scope.strip("/").split("/")
    if "agents" in parts:
        return "agent"
    if "projects" in parts:
        return "project"
    if "providers" in parts:
        return "resource"
    return "resource group" if "resourceGroups" in parts else "subscription"


def window_days(e):
    """The activity window, read from the field name (operations_90d)."""
    keys = {k for a in e["activity"] for k in a if k.startswith("operations_")}
    (key,) = keys
    return int(re.fullmatch(r"operations_(\d+)d", key)[1]), key


def load(e=None):
    e = estate() if e is None else e
    days, _ = window_days(e)
    return {"exported_at": e["exported_at"], **{p: len(e[p]) for p in PARTS}, "activity_days": days}


# ---- roles: who holds what, and do they use it?
def roles_vs_activity(e=None):
    """Join each role assignment to the activity for the same principal on the same resource. Three outcomes: used,
    a recorded zero, or no activity row at all. No row is not zero: the export can't say either way."""
    e = estate() if e is None else e
    _, key = window_days(e)
    ops = {(a["principal"], a["resource"]): a[key] for a in e["activity"]}
    kind = {i["name"]: i["type"] for i in e["identities"]}
    rows = []
    for r in e["role_assignments"]:
        n = ops.get((r["principal"], scope_name(r["scope"])))
        status = "no activity row" if n is None else ("zero" if n == 0 else "used")
        rows.append({"principal": r["principal"], "type": kind[r["principal"]], "role": r["role"],
                     "scope": scope_name(r["scope"]), "level": scope_level(r["scope"]), key: n, "status": status})
    c = Counter(x["status"] for x in rows)
    return {"assignments": len(rows), "used": c["used"], "zero": c["zero"], "no_activity_row": c["no activity row"],
            "rows": rows}


def unused(e=None):
    """Broad roles with a recorded zero: the evidence is the activity itself."""
    rows = roles_vs_activity(e)["rows"]
    return [r for r in rows if r["status"] == "zero" and r["role"] in BROAD]


def agent_scope_cli(e=None):
    """Foundry Agent Consumer at the account scope reaches every agent endpoint in every project under the resource.
    For now (December 2026) the portal assigns it only there; the Azure CLI assigns it at project or agent scope."""
    e = estate() if e is None else e
    ids = {i["name"]: i["principalId"] for i in e["identities"]}
    at_account = [r for r in e["role_assignments"] if r["role"] == AGENT_CONSUMER and scope_level(r["scope"]) == "resource"]
    return {"agent_consumer_assignments": sum(r["role"] == AGENT_CONSUMER for r in e["role_assignments"]),
            "at_account_scope": [{"principal": r["principal"], "scope": scope_name(r["scope"])} for r in at_account],
            "cli_agent_scope": ("az role assignment create --assignee-object-id <principalId> "
                                "--assignee-principal-type <ServicePrincipal or Group> "
                                f"--role {AGENT_CONSUMER_ID} "
                                "--scope \"$ACCOUNT_ID/projects/<project>/agents/<agent>\""),
            "example_principal_id": ids[at_account[0]["principal"]] if at_account else None}


def fix_plan(e=None):
    """Every broad role gets a decision: a recorded zero is removed; a used one stays only for a job that needs the
    control plane, here deploying. The agents' grants are narrowed; no activity row means the owner is asked first."""
    e = estate() if e is None else e
    ra, (_, key) = roles_vs_activity(e), window_days(e)
    ids = {i["name"]: i["principalId"] for i in e["identities"]}
    remove = [r for r in ra["rows"] if r["status"] == "zero" and r["role"] in BROAD]
    keep = [r for r in ra["rows"] if r["status"] == "used" and r["role"] in BROAD]
    narrow = [r for r in ra["rows"] if r["role"] == AGENT_CONSUMER and r["level"] == "resource"
              and r["type"] == "agent identity"]
    confirm = [r for r in ra["rows"] if r["status"] == "no activity row"]
    return {"remove": [{"principal": r["principal"], "role": r["role"], "scope": r["scope"],
                        "cli": f"az role assignment delete --assignee {ids[r['principal']]} --role {r['role']} "
                               f"--scope <{r['scope']} resource ID>"} for r in remove],
            "narrow": {"count": len(narrow), "to": "project or agent scope (Azure CLI)",
                       "principals": [r["principal"] for r in narrow]},
            "confirm_with_owners": {"count": len(confirm), "why": "no activity row: no record is not zero",
                                    "principals": [f"{r['principal']} ({r['role']})" for r in confirm]},
            "keep": [{"principal": r["principal"], "role": r["role"], "scope": r["scope"], key: r[key],
                      "why": f"in use: deploying is its job, scoped to one {r['level']}"} for r in keep],
            "if_a_need_appears": "the narrow Foundry role at the smallest scope, never Contributor"}


# ---- keys
def connections(e=None):
    e = estate() if e is None else e
    local_off = {r["name"]: r["disableLocalAuth"] for r in e["resources"]}
    rows = [{"name": c["name"], "project": c["project"].split("/")[-1], "target": c["target"], "authType": c["authType"],
             "target_refuses_keys": local_off.get(c["target"])} for c in e["connections"]]
    return {"connections": len(rows), "by_auth": dict(Counter(r["authType"] for r in rows)),
            "key_based": [r for r in rows if r["authType"] != "EntraID"]}


def keyless(e=None):
    """The steps for each key-based connection, in order: the role first, then callers move to Entra ID, then the key goes."""
    e = estate() if e is None else e
    steps = []
    for c in connections(e)["key_based"]:
        steps.append({"connection": c["name"], "project": c["project"], "target": c["target"], "steps": [
            f"1. role on {c['target']} for the identity that calls it: Search Index Data Reader, read only; wait until it "
            "works (up to ten minutes)",
            "2. recreate the connection with Microsoft Entra ID (authType AAD, as in Lesson 4.6), and test it",
            "3. delete the stored key" + (": the target already refuses keys (disableLocalAuth: true)"
                                          if c["target_refuses_keys"] else ""),
            f"4. keep local authentication off on {c['target']}"]})
    return steps


def key_vault(e=None):
    e = estate() if e is None else e
    _, key = window_days(e)
    vaults = [r for r in e["resources"] if r["type"] == "Microsoft.KeyVault/vaults"]
    ops = {(a["principal"], a["resource"]): a[key] for a in e["activity"]}
    out = []
    for v in vaults:
        readers = [{"principal": r["principal"], "role": r["role"], key: ops.get((r["principal"], v["name"]))}
                   for r in e["role_assignments"] if scope_name(r["scope"]) == v["name"]]
        out.append({"vault": v["name"], "publicNetworkAccess": v["publicNetworkAccess"], "roles": readers})
    # Foundry stores a secret only for connections that don't use Microsoft Entra ID (Microsoft Learn, Key Vault connection)
    return {"vaults": out, "project_connections_with_a_secret": len(connections(e)["key_based"])}


# ---- network
def network(e=None):
    e = estate() if e is None else e
    data = [r for r in e["resources"] if r["type"] not in MONITORING]
    mon = [r for r in e["resources"] if r["type"] in MONITORING]
    return {"ai_resources": len(data),
            "closed": [r["name"] for r in data if r["publicNetworkAccess"] == "Disabled"],
            "open": [r["name"] for r in data if r["publicNetworkAccess"] != "Disabled"],
            "monitoring_open": [r["name"] for r in mon if r["publicNetworkAccess"] != "Disabled"],
            "monitoring_note": "Application Insights: closed through an Azure Monitor private link scope, its own item"}


STEPS = {f.__name__: f for f in (load, agent_scope_cli, roles_vs_activity, unused, fix_plan, connections, keyless,
                                 key_vault, network)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=STEPS)
    print(json.dumps(STEPS[ap.parse_args().step](), indent=1))
