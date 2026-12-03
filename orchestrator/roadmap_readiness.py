"""Read-only readiness report; planning is not execution authorization."""
from collections import Counter
from roadmap_queue import dependencies_accepted, validate_dependencies
from roadmap_acceptance import valid_acceptance_receipt

def readiness(backlog, records, supported):
    missions = backlog["missions"]
    validate_dependencies(missions)
    result = {}
    for task in missions:
        mission = task["id"]
        state = records.get(mission, {}).get("state")
        if state == "accepted":
            reason = "completed" if valid_acceptance_receipt(mission, records.get(mission, {})) else "invalid_acceptance_receipt"
        elif state == "passed":
            reason = "completed"
        elif task["gate"] != "engineering":
            reason = "external_gate"
        elif task["execution"] != "enabled":
            reason = "disabled"
        elif mission not in supported:
            reason = "missing_contract"
        elif not dependencies_accepted(task, records):
            reason = "waiting_for_predecessor"
        elif state is not None:
            reason = "existing_checkpoint"
        else:
            reason = "candidate"
        result[mission] = reason
    return result

def readiness_counts(backlog, records, supported):
    return dict(sorted(Counter(readiness(backlog, records, supported).values()).items()))
