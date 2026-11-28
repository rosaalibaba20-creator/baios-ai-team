"""Deterministic, offline task selector. No credentials or model calls."""
import json
from pathlib import Path

def select(queue, budget):
    if budget.get("mode") != "manual" or budget.get("scheduled_runs_enabled"):
        raise ValueError("Unapproved execution policy")
    tasks = queue["tasks"]
    ids = {t["id"]: t for t in tasks}
    if len(ids) != len(tasks):
        raise ValueError("Duplicate task IDs")
    for t in tasks:
        if t["status"] not in {"pending", "ready_for_manual_test"}:
            continue
        if t["id"] in {"TEAM-005", "TEAM-006"}:
            continue
        if all(ids.get(d, {}).get("status") in {"completed", "completed_pilot"} for d in t.get("depends_on", [])):
            return t["id"]
    return None

def main():
    root = Path(__file__).resolve().parents[1] / "state"
    queue = json.loads((root / "task-queue.json").read_text())
    budget = json.loads((root / "budget-policy.json").read_text())
    print(json.dumps({"next_task": select(queue, budget), "mode": "plan_only", "api_calls": 0}))

if __name__ == "__main__":
    main()
