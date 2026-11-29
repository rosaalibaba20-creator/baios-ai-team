"""Select roadmap work without treating planned work as executable."""
import json
from pathlib import Path

GATES = {"engineering", "staging", "owner", "post_mvp"}

def select_roadmap(backlog, records, enabled_handlers):
    missions = backlog["missions"]
    ids = [m["id"] for m in missions]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate roadmap mission")
    for mission in missions:
        if mission["gate"] not in GATES:
            raise ValueError("Unknown roadmap gate")
    for mission in missions:
        key = mission["id"]
        if (mission["gate"] == "engineering"
                and mission["status"] == "planned"
                and mission["execution"] == "enabled"
                and key in enabled_handlers
                and key not in records):
            return mission
    return None

def load_backlog():
    return json.loads((Path(__file__).resolve().parents[1] / "state/product-roadmap-backlog.json").read_text(encoding="utf-8"))
