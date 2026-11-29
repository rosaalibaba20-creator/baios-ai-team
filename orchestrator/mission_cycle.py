"""Mission execution on a persistent filesystem; approved briefs only."""
import json
import os
from pathlib import Path
from mission_ledger import MissionLedger
from sol_team import run_team

def cycle(queue, policy, directory, owner, execute=run_team):
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    ledger = MissionLedger(root / "missions.sqlite")
    for task in queue["tasks"]:
        if task.get("status") != "ready_for_live_test":
            continue
        mission = task["id"]
        if not mission.isascii() or not mission.replace("-", "").isalnum():
            raise ValueError("Invalid mission identifier")
        if task.get("kind") != "synthetic_phone_validation":
            raise ValueError("Unreviewed source disclosure prohibited")
        if not ledger.claim(mission, owner):
            continue
        try:
            results = execute(policy)
            target = root / (mission + ".json")
            temp = root / (mission + ".tmp")
            temp.write_text(json.dumps(results, indent=2))
            os.replace(temp, target)
            passed = bool(results) and all(v["status"] == "passed" for v in results.values())
            ledger.finish(mission, owner, "passed" if passed else "failed")
            return mission, passed
        except Exception:
            ledger.finish(mission, owner, "failed")
            raise
    return None, False
