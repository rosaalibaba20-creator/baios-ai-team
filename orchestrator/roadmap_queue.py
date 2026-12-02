"""Select roadmap work without treating planned work as executable."""
import json
from pathlib import Path
from recovery_authorization import recovery_requested
from mission_contracts import CONTRACTS

GATES = {"engineering", "staging", "owner", "post_mvp"}
SUPPORTED_ENGINEERING = frozenset(CONTRACTS)
RESUMABLE = frozenset({"generated", "generating", "awaiting_ci", "ci_failed", "validation_failed"})

def select_roadmap(backlog, records, enabled_handlers):
    missions = backlog["missions"]
    ids = [m["id"] for m in missions]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate roadmap mission")
    for mission in missions:
        if mission["gate"] not in GATES:
            raise ValueError("Unknown roadmap gate")
    eligible = [m for m in missions if m["gate"] == "engineering"
                and m["status"] == "planned" and m["execution"] == "enabled"
                and m["id"] in enabled_handlers]
    # Resume durable work before paying for new work; terminal records are not replayed.
    return next((m for m in eligible if (records.get(m["id"], {}).get("state") in RESUMABLE or recovery_requested(m, records.get(m["id"], {})))),
                next((m for m in eligible if m["id"] not in records), None))

def load_backlog():
    return json.loads((Path(__file__).resolve().parents[1] / "state/product-roadmap-backlog.json").read_text(encoding="utf-8"))
