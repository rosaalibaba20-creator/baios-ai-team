"""Exact-record, opt-in, single-proposal recovery authorization."""
MISSION = "club-report-summary"
AUTHORIZATION = "club-report-summary-pr16-probe-46882605283"
CORE_BASE = "82e17e0881ef7a1d8114281f4f8babe7a77a6574"
EXPECTED = {"state": "quarantined", "owner": [46881229571, 1],
            "base": CORE_BASE, "recovery_batches": 1, "attempt": 2,
            "last_failure": "manifest_review"}

def approved_recovery(task, record, base):
    return (task.get("id") == MISSION
            and task.get("recovery_authorization") == AUTHORIZATION
            and base == CORE_BASE and record == EXPECTED)

def recovery_requested(task, record):
    return approved_recovery(task, record, record.get("base"))
