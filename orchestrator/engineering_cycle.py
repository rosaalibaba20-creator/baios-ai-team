"""Bounded engineering cycle; publication follows durable validation checkpoint."""
import subprocess
from recovery_authorization import approved_recovery, AUTHORIZATION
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
        if base != record["base"]:
            return "head_changed"
        publisher.prepare_manifest(mission, record["base"], record["changes"], paths)
        proposal = publisher.publish_manifest(mission, record["base"], record["changes"], paths)
        if proposal is None:
            return "awaiting_core_branch"
        ledger.save(mission, {**record, **proposal, "state": "awaiting_ci"})
        return "awaiting_ci"
    # Permit one bounded recovery batch after a known validation failure.
    # Never replay an interrupted or ambiguous provider request.
    recovery = record.get("recovery_batches", 0)
    authorized = approved_recovery(task, record, base)
    if authorized:
        recovery += 1
    elif state == "validation_failed":
        if recovery >= 1:
            ledger.save(mission, {**record, "state": "quarantined"})
            return "quarantined"
        recovery += 1
    elif state:
        return state
    started = {"state": "generating", "owner": owner, "base": base,
               "recovery_batches": recovery}
    if authorized:
        started.update({"prior_quarantine": record.copy(), "consumed_authorization": AUTHORIZATION})
    ledger.save(mission, started)
    feedback = "\nPrevious batch failed validation; correct the proposal." if recovery else ""
    max_attempts = 1 if authorized else 2
    for attempt in range(1, max_attempts + 1):
        try:
            changes = generate(task["spec"] + feedback, paths, f"{mission}-recovery-{recovery}-{attempt}" if recovery else f"{mission}-{attempt}")
            changes = reviewed_manifest(changes)
            if changes is None:
                ok, reason = False, "manifest_review"
            else:
                ok, diagnostic = validate(core, changes, paths, image)
                reason = {"Isolated validation failed": "isolated_tests", "Independent acceptance failed": "acceptance", "No independent acceptance harness for source mission": "missing_harness"}.get(diagnostic, "validation")
        except (subprocess.SubprocessError, OSError, RuntimeError):
            # Provider or environment failure may have an ambiguous outcome. Never replay it.
            ledger.save(mission, {**started, "state": "interrupted",
                                  "last_failure": "ambiguous_execution", "attempt": attempt})
            return "interrupted"
        except (ValueError, SyntaxError):
            ok, reason = False, "invalid_proposal"
        if ok:
            # Public runtime ledger must contain only the bounded synthetic manifest.
            if mission != "club-report-summary":
                raise ValueError("Public ledger source mission is not approved")
            ledger.save(mission, {**started, "state": "generated", "changes": changes})
            return "awaiting_core_branch"
        ledger.save(mission, {**started, "last_failure": reason, "attempt": attempt})
        feedback = "\nPrevious proposal failed validation: " + reason + ". Correct the proposal."
    terminal = "quarantined" if recovery else "validation_failed"
    ledger.save(mission, {**started, "state": terminal, "last_failure": reason, "attempt": max_attempts})
    return terminal
