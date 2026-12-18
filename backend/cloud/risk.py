"""Agent risk score 1-5 (contract C12). Start at 1, each rule counts once, cap at 5.

  ADMIN_ROLE +2 · WILDCARD_ACTION +2 · SENSITIVE_DATA_ACCESS or DATA_WRITE +1
  PUBLIC_EXPOSURE or CROSS_ACCOUNT_TRUST +1 · PASSROLE or SECRETS_ACCESS +1 · NO_OWNER_TAG +1
"""
RULES = [
    ({"ADMIN_ROLE"}, 2, "admin role +2"),
    ({"WILDCARD_ACTION"}, 2, "wildcard action +2"),
    ({"SENSITIVE_DATA_ACCESS", "DATA_WRITE"}, 1, "touches sensitive data or can write data +1"),
    ({"PUBLIC_EXPOSURE", "CROSS_ACCOUNT_TRUST"}, 1, "reachable from outside +1"),
    ({"PASSROLE", "SECRETS_ACCESS"}, 1, "can pass roles or read secrets +1"),
    ({"NO_OWNER_TAG"}, 1, "no owner +1"),
]


def score(codes) -> tuple[int, list[str]]:
    codes = set(codes)
    total, reasons = 1, []
    for group, points, reason in RULES:
        if codes & group:
            total += points
            reasons.append(reason)
    return min(total, 5), reasons
