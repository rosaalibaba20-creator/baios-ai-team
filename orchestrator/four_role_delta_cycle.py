"""Durable four-role coordination, one paid invocation per scheduler cycle."""
from four_role_delta_contract import (MISSION, SOURCE, TEST, PATHS, ROLES, AUTHORIZATION,
                                      CORE_BASE, manifest, parse_role, prompt)
from isolated_validation import validate_isolated

MAX_ATTEMPTS = 2
POLICY = {"live_execution_enabled": True, "cost_policy": "owner_authorized_no_per_call_cost_gate"}

def advance_delta(ledger, publisher, owner, core, base, image, provider, validate=validate_isolated):
    if base != CORE_BASE:
        return "head_changed"
    if ledger.records.get("shared-kernel-acceptance-v1", {}).get("state") != "offline_passed":
        return "waiting_for_predecessor"
    if any((core / path).exists() or (core / path).is_symlink() for path in PATHS):
        return "head_changed"
    record = ledger.records.get(MISSION, {})
    if record and (record.get("base") != base or record.get("authorization") != AUTHORIZATION):
        return "quarantined"
    state = record.get("state")
    if state in {"passed", "quarantined", "interrupted"}:
        return state
    if state in {"awaiting_ci", "ci_failed"}:
        status, url = publisher.observe_ci(record)
        ledger.save(MISSION, {**record, "state": status, "ci": url})
        return status
    if state == "generated":
        changes = manifest()
        publisher.prepare_manifest(MISSION, base, changes, set(PATHS))
        proposal = publisher.publish_manifest(MISSION, base, changes, set(PATHS))
        if proposal is None:
            return "awaiting_core_branch"
        ledger.save(MISSION, {**record, **proposal, "state": "awaiting_ci"})
        return "awaiting_ci"
    roles = {name: dict(value) for name, value in record.get("roles", {}).items()}
    if set(roles) - set(ROLES):
        return "quarantined"
    for name in ROLES:
        item = roles.get(name, {})
        if item.get("status") == "running":
            # A previously reserved provider call may have been billed.
            ledger.save(MISSION, {**record, "state": "interrupted"})
            return "interrupted"
        if item and (item.get("status") not in {"passed", "retry"} or
                     type(item.get("attempt")) is not int or not 1 <= item["attempt"] <= MAX_ATTEMPTS):
            return "quarantined"
    pending = next((name for name in ROLES if roles.get(name, {}).get("status") != "passed"), None)
    if pending is None:
        changes = manifest()
        try:
            passed, _ = validate(core, changes, set(PATHS), image)
        except Exception:
            passed = False
        status = "generated" if passed else "quarantined"
        ledger.save(MISSION, {**record, "state": status})
        return "awaiting_core_branch" if passed else status
    if any(name in roles for name in ROLES[ROLES.index(pending)+1:]):
        return "quarantined"
    attempt = roles.get(pending, {}).get("attempt", 0) + 1
    if attempt > MAX_ATTEMPTS:
        return "quarantined"
    roles[pending] = {"status": "running", "attempt": attempt, "owner": owner}
    started = {"state": "role_running", "base": base, "owner": owner,
               "authorization": AUTHORIZATION, "roles": roles}
    ledger.save(MISSION, started)
    try:
        raw = provider(prompt(pending, retry=attempt > 1), ledger=None,
                       call_id="ROADMAP-DELTA-" + pending.upper() + "-" + str(attempt),
                       maximum_cents=1, policy=POLICY)
    except Exception:
        ledger.save(MISSION, {**started, "state": "interrupted"})
        return "interrupted"
    valid = parse_role(pending, raw)
    roles = {name: dict(value) for name, value in roles.items()}
    roles[pending]["status"] = "passed" if valid else ("retry" if attempt < MAX_ATTEMPTS else "failed")
    status = "role_progress" if valid else ("retry_roles" if attempt < MAX_ATTEMPTS else "quarantined")
    ledger.save(MISSION, {**started, "roles": roles, "state": status})
    return status
