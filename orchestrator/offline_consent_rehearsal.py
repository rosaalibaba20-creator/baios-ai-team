"""Offline rehearsal only: no GitHub writes, provider calls or live ledger."""
from consent_boundary_contract import TEST_PATH, TRUSTED_TEST, reviewed_consent_manifest
from isolated_validation import validate_isolated

MISSION = "club-consent"

def rehearse_consent(core, image, records, validate=validate_isolated):
    """Return a new synthetic ledger; never mutate the caller's records."""
    if records.get("club-report-summary", {}).get("state") != "passed":
        return records.copy(), "waiting_for_predecessor"
    if MISSION in records:
        return records.copy(), "already_recorded"
    manifest = reviewed_consent_manifest({TEST_PATH: TRUSTED_TEST})
    if manifest is None:
        raise RuntimeError("Trusted contract rejected")
    passed, reason = validate(core, manifest, {TEST_PATH}, image)
    state = "offline_passed" if passed else "offline_failed"
    return {**records, MISSION: {"state": state, "mode": "synthetic_rehearsal"}}, state
