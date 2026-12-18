"""Turns an agent's grants into findings and "what data can it reach" (C12).

Rules:
  "*" or "service:*"                         -> WILDCARD_ACTION (high)
  AdministratorAccess / Owner / Contributor at subscription / roles/owner, roles/editor
                                              -> ADMIN_ROLE (high)
  write on a data store                      -> DATA_WRITE (medium)
  any access to a sensitive data store        -> SENSITIVE_DATA_ACCESS (high)
     (tagged sensitivity=high, or named like kyc / customer / payroll / hr / pii)
  iam:PassRole                                -> PASSROLE (high)
  secret access (Secrets Manager, Key Vault, Secret Manager) -> SECRETS_ACCESS (high)
  identity usable from another account or "*" -> CROSS_ACCOUNT_TRUST (high)
  reachable from the internet / allUsers      -> PUBLIC_EXPOSURE (high)
  no owner tag                                -> NO_OWNER_TAG (low)
"""
import re

from cloud.model import DataAccess, Finding, Permissions, RawAgent

# long words may appear anywhere ("customertransactions"); short ones only as their own
# part of the name ("hr-exports" yes, "company" no - it contains "pan")
SENSITIVE_NAME = re.compile(r"(kyc|customer|payroll|salary|patient|aadhaar|"
                            r"(^|[-_.])(hr|pii|pan)([-_.]|$))", re.I)


def is_sensitive(name: str, tagged: list[str]) -> bool:
    return name in tagged or bool(SENSITIVE_NAME.search(name))


def analyze(raw: RawAgent) -> tuple[Permissions, list[DataAccess], list[Finding]]:
    findings: dict[str, Finding] = {}

    def add(code, severity, detail):
        findings.setdefault(code, Finding(code=code, severity=severity, detail=detail))

    actions = sorted({g.permission for g in raw.grants})
    admin = any(g.effect == "admin" for g in raw.grants)
    wildcard = any(g.effect == "wildcard" for g in raw.grants)

    data: dict[str, DataAccess] = {}
    for g in raw.grants:
        if g.effect == "wildcard":
            add("WILDCARD_ACTION", "high", f"{g.permission} on {g.resource}")
        if g.effect == "admin":
            add("ADMIN_ROLE", "high", f"{g.permission} on {g.resource}")
        if g.effect == "passrole":
            add("PASSROLE", "high", f"{g.permission} on {g.resource}")
        if g.effect == "secrets":
            add("SECRETS_ACCESS", "high", f"{g.permission} on {g.resource}")
        if g.effect in ("read", "write", "wildcard") and g.resource not in ("*", "") \
                and g.resource_type != "resource":
            access = "read" if g.effect == "read" else "write"
            sensitive = is_sensitive(g.resource, raw.sensitive_stores)
            prev = data.get(g.resource)
            if prev is None or (prev.access == "read" and access == "write"):
                data[g.resource] = DataAccess(type=g.resource_type, name=g.resource,
                                              access=access, sensitive=sensitive)

    for d in data.values():
        if d.access == "write":
            add("DATA_WRITE", "medium", f"can write {d.type} {d.name}")
        if d.sensitive:
            add("SENSITIVE_DATA_ACCESS", "high", f"can {d.access} sensitive {d.type} {d.name}")

    for p in raw.trust_principals:
        if p == "*" or (p.isdigit() and p != raw.account) or p.startswith("arn:aws:iam::") \
                and p.split(":")[4] != raw.account:
            add("CROSS_ACCOUNT_TRUST", "high", f"identity can be used by {p}")
    if raw.public:
        add("PUBLIC_EXPOSURE", "high", "reachable from the internet")
    if not raw.owner:
        add("NO_OWNER_TAG", "low", "no owner tag: nobody is accountable for this agent")

    return (Permissions(actions=actions, admin=admin, wildcard=wildcard),
            sorted(data.values(), key=lambda d: (not d.sensitive, d.name)), list(findings.values()))
