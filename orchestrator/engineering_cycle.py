"""Bounded engineering cycle; publication follows durable validation checkpoint."""
import subprocess
from publication_review import reviewed_manifest
from engineering_generator import generate_patch
from isolated_validation import validate_isolated

def advance_engineering(task, ledger, publisher, owner, core, base, image,
                        generate=generate_patch, validate=validate_isolated):
    mission = task["id"]
    if task.get("gate") != "engineering" or task.get("execution") != "enabled":
        raise ValueError("Engineering mission not enabled")
    paths = set(task["allowed_paths"])
    record = ledger.records.get(mission, {})
    state = record.get("state")
    if state in {"awaiting_ci", "ci_failed"}:
        status, url = publisher.observe_ci(record)
        ledger.save(mission, {**record, "state": status, "ci": url})
        return status
    if state == "generating":
        if ledger.previous_finished(*record["owner"]):
            ledger.save(mission, {**record, "state": "interrupted"})
            return "interrupted"
        return "busy"
    if state == "generated":
        if reviewed_manifest(record["changes"]) != record["changes"]:
            return "awaiting_security_review"
        proposal = publisher.publish_manifest(mission, record["base"], record["changes"], paths)
        if proposal is None:
            return "awaiting_core_branch"
        ledger.save(mission, {**record, **proposal, "state": "awaiting_ci"})
        return "awaiting_ci"
    if state:
        return state
    started = {"state": "generating", "owner": owner, "base": base}
    ledger.save(mission, started)
    feedback = ""
    for attempt in range(1, 3):
        try:
            changes = generate(task["spec"] + feedback, paths, f"{mission}-{attempt}")
            changes = reviewed_manifest(changes)
            ok = changes is not None and validate(core, changes, paths, image)[0]
        except (ValueError, SyntaxError, subprocess.TimeoutExpired, OSError):
            ok = False
        if ok:
            # Public runtime ledger must contain only the bounded synthetic manifest.
            if mission != "club-report-summary":
                raise ValueError("Public ledger source mission is not approved")
            ledger.save(mission, {**started, "state": "generated", "changes": changes})
            return "awaiting_core_branch"
        feedback = "\nPrevious proposal failed validation. Correct the proposal."
    ledger.save(mission, {**started, "state": "validation_failed"})
    return "validation_failed"
