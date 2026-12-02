"""Durable no-provider Shared Kernel validation mission.

This is operational validation, not generated product source or paid AI work.
"""
from migration_acceptance_contract import CORE_BASE
from shared_kernel_contract import TEST_PATH, TRUSTED_TEST, reviewed_shared_manifest
from isolated_validation import validate_isolated

MISSION = "shared-kernel-validation-v1"

def advance_shared_validation(ledger, owner, core, base, image, validate=validate_isolated):
    if MISSION in ledger.records:
        return "already_recorded"
    if base != CORE_BASE:
        return "head_changed"
    if ledger.records.get("club-consent-probe-v1", {}).get("state") != "passed":
        return "waiting_for_predecessor"
    manifest = reviewed_shared_manifest({TEST_PATH: TRUSTED_TEST})
    if manifest is None:
        raise RuntimeError("Unreviewed validation manifest")
    started = {"state": "offline_running", "mode": "deterministic_validation",
               "base": base, "owner": owner}
    ledger.save(MISSION, started)
    try:
        passed, _ = validate(core, manifest, {TEST_PATH}, image)
    except Exception:
        ledger.save(MISSION, {**started, "state": "offline_interrupted"})
        return "offline_interrupted"
    state = "offline_passed" if passed else "offline_failed"
    ledger.save(MISSION, {**started, "state": state})
    return state
