"""Mission execution on a persistent filesystem; approved briefs only."""
import json
import os
from pathlib import Path
from mission_ledger import MissionLedger
from sol_team import MISSIONS, run_team


def result_path(root, mission):
    if not mission.isascii() or not mission.replace("-", "").isalnum():
        raise ValueError("Invalid mission identifier")
    return root / (mission + ".json")


def all_roles_passed(results):
    return isinstance(results, dict) and results.keys() == MISSIONS.keys() and all(
        isinstance(result, dict) and result.get("status") == "passed"
        for result in results.values()
    )


def recover_interrupted(directory, mission, previous_owner, owner, *, confirmed_stopped=False):
    """Finalize an interrupted attempt from its committed result without reissuing it."""
    root = Path(directory)
    target = result_path(root, mission)
    ledger = MissionLedger(root / "missions.sqlite")
    if not ledger.recover(mission, previous_owner, owner, confirmed_stopped=confirmed_stopped):
        return None, False
    try:
        results = json.loads(target.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        results = None
    passed = all_roles_passed(results)
    ledger.finish(mission, owner, "passed" if passed else "failed")
    return mission, passed

def cycle(queue, policy, directory, owner, execute=run_team):
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    ledger = MissionLedger(root / "missions.sqlite")
    for task in queue["tasks"]:
        if task.get("status") != "ready_for_live_test":
            continue
        mission = task["id"]
        target = result_path(root, mission)
        if task.get("kind") != "synthetic_phone_validation":
            raise ValueError("Unreviewed source disclosure prohibited")
        if not ledger.claim(mission, owner):
            continue
        try:
            results = execute(policy)
            temp = target.with_suffix(".tmp")
            temp.write_text(json.dumps(results, indent=2), encoding="utf-8")
            os.replace(temp, target)
            passed = all_roles_passed(results)
            ledger.finish(mission, owner, "passed" if passed else "failed")
            return mission, passed
        except Exception:
            ledger.finish(mission, owner, "failed")
            raise
    return None, False
