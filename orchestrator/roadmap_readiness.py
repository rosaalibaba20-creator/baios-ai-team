"""Read-only readiness report; planning is not execution authorization."""
from collections import Counter

def readiness(backlog, records, supported):
    missions = backlog["missions"]
    result = {}
    for task in missions:
        mission = task["id"]
        if mission in result:
            raise ValueError("Duplicate roadmap mission")
        state = records.get(mission, {}).get("state")
        if state == "passed":
            reason = "completed"
        elif task["gate"] != "engineering":
            reason = "external_gate"
        elif task["execution"] != "enabled":
            reason = "disabled"
        elif mission not in supported:
            reason = "missing_contract"
        elif state is not None:
            reason = "existing_checkpoint"
        else:
            reason = "candidate"
        result[mission] = reason
    return result

def readiness_counts(backlog, records, supported):
    return dict(sorted(Counter(readiness(backlog, records, supported).values()).items()))
