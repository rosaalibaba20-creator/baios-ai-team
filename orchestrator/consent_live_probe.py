"""One explicitly authorized consent probe, with a durable pre-call checkpoint.

The provider returns a bounded classification, never executable source.
No raw response is written to the public ledger. Ambiguous attempts cannot replay.
"""
import json
from consent_boundary_contract import TEST_PATH, TRUSTED_TEST
from isolated_validation import validate_isolated

MISSION = "club-consent-probe-v1"
CORE_BASE = "82e17e0881ef7a1d8114281f4f8babe7a77a6574"
AUTHORIZATION = "owner-pr21-consent-once"
PROMPT = ('Classify these eight synthetic consent inputs in order: false, null, 0, 1, '
          '"true", "false", [], {}. Membership requires Python consent is True. '
          'Return exactly a JSON array of eight strings, each "reject" or "accept". '
          'No code, tools, real data or other content.')

def advance_consent_probe(ledger, owner, core, base, image, provider,
                          validate=validate_isolated):
    if base != CORE_BASE:
        return "head_changed"
    if ledger.records.get("club-report-summary", {}).get("state") != "passed":
        return "waiting_for_predecessor"
    if MISSION in ledger.records:
        return "already_recorded"
    # Preflight the reviewed deterministic test before consuming authorization.
    passed, _ = validate(core, {TEST_PATH: TRUSTED_TEST}, {TEST_PATH}, image)
    if not passed:
        return "preflight_failed"
    started = {"state": "generating", "owner": owner, "base": base,
               "consumed_authorization": AUTHORIZATION, "attempt": 1}
    ledger.save(MISSION, started)
    try:
        raw = provider(PROMPT, ledger=None, call_id="ROADMAP-CLUB-CONSENT-1",
                       maximum_cents=1,
                       policy={"live_execution_enabled": True,
                               "cost_policy": "owner_authorized_no_per_call_cost_gate"})
        if not isinstance(raw, str) or len(raw) > 512:
            raise ValueError("Invalid classification")
        accepted = json.loads(raw) == ["reject"] * 8
    except ValueError:
        accepted = False
    except Exception:
        ledger.save(MISSION, {**started, "state": "interrupted"})
        return "interrupted"
    state = "passed" if accepted else "quarantined"
    ledger.save(MISSION, {**started, "state": state})
    return state
