"""Select roadmap work without treating planned work as executable."""
import json
from pathlib import Path
from recovery_authorization import recovery_requested
from mission_contracts import CONTRACTS
from roadmap_acceptance import valid_acceptance_receipt

GATES = {"engineering", "staging", "owner", "post_mvp"}
SUPPORTED_ENGINEERING = frozenset(CONTRACTS)
RESUMABLE = frozenset({"generated", "generating", "awaiting_ci", "ci_failed", "validation_failed"})

def validate_dependencies(missions):
    """Require explicit dependencies to reference earlier, distinct missions."""
    seen = set()
    for mission in missions:
        mission_id = mission["id"]
        if mission_id in seen:
            raise ValueError("Duplicate roadmap mission")
        dependencies = mission.get("depends_on", [])
        if (not isinstance(dependencies, list)
                or any(type(dep) is not str or dep not in seen for dep in dependencies)
                or len(dependencies) != len(set(dependencies))):
            raise ValueError("Invalid or out-of-order roadmap dependency")
        seen.add(mission_id)


def dependencies_accepted(mission, records):
    """CI passed is not acceptance; a trusted acceptance writer is required."""
    return all(valid_acceptance_receipt(dep, records.get(dep, {}))
               for dep in mission.get("depends_on", []))


def select_roadmap(backlog, records, enabled_handlers):
    missions = backlog["missions"]
    validate_dependencies(missions)
    for mission in missions:
        if mission["gate"] not in GATES:
            raise ValueError("Unknown roadmap gate")
    eligible = [m for m in missions if m["gate"] == "engineering"
                and m["status"] == "planned" and m["execution"] == "enabled"
                and m["id"] in enabled_handlers
                and dependencies_accepted(m, records)]
    # Resume durable work before paying for new work; terminal records are not replayed.
    return next((m for m in eligible if (records.get(m["id"], {}).get("state") in RESUMABLE or recovery_requested(m, records.get(m["id"], {})))),
                next((m for m in eligible if m["id"] not in records), None))

def load_backlog():
    return json.loads((Path(__file__).resolve().parents[1] / "state/product-roadmap-backlog.json").read_text(encoding="utf-8"))
