"""Bounded offline mission for the durable scheduled engine.

A passing receipt is baseline validation only, not product development.
No model, external service, Core writes or generated source.
"""
from migration_acceptance_contract import CORE_BASE
from shared_kernel_contract import TEST_PATH, TRUSTED_TEST, reviewed_shared_manifest
from isolated_validation import validate_isolated

MISSION = "shared-kernel-acceptance-v1"
PREDECESSORS = ("club-report-summary", "club-consent-probe-v1")

def advance_shared_kernel(ledger, owner, core, base, image, validate=validate_isolated):
    if MISSION in ledger.records:
        return "already_recorded"
    if base != CORE_BASE:
        return "head_changed"
    if any(ledger.records.get(m, {}).get("state") != "passed" for m in PREDECESSORS):
        return "waiting_for_predecessor"
    manifest = reviewed_shared_manifest({TEST_PATH: TRUSTED_TEST})
    if manifest is None:
        raise RuntimeError("Trusted Shared Kernel contract rejected")
    started = {"state": "offline_running", "mode": "deterministic_acceptance",
               "base": base, "owner": owner, "attempt": 1}
    ledger.save(MISSION, started)
    try:
        passed, _ = validate(core, manifest, {TEST_PATH}, image)
    except Exception:
        ledger.save(MISSION, {**started, "state": "offline_interrupted"})
        return "interrupted"
    state = "offline_passed" if passed else "offline_failed"
    ledger.save(MISSION, {**started, "state": state})
    return state


def advance_or_observe(ledger, owner, core, base, image, validate=validate_isolated):
    """One canonical mission; retained incomplete receipts fail closed, never replay."""
    legacy = "shared-kernel-validation-v1"
    if legacy in ledger.records:
        # This alternate mission was never released. Do not silently replay it.
        return "offline_interrupted"
    if MISSION not in ledger.records:
        return advance_shared_kernel(ledger, owner, core, base, image, validate)
    record = ledger.records[MISSION]
    if record.get("base") != base or base != CORE_BASE:
        return "head_changed"
    state = record.get("state")
    if state in ("offline_passed", "offline_failed"):
        return state
    return "offline_interrupted"
