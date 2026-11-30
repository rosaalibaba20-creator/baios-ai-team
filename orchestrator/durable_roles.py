"""Durable, bounded recovery of individual synthetic regression roles."""
from role_batch import run_roles

MAX_ATTEMPTS = 2


def advance_roles(task, ledger, owner, base, roles, invoke, sanitize, verify, seeds):
    mission = task["id"]
    previous = ledger.records.get(mission, {})
    saved = {name: dict(value) for name, value in previous.get("roles", {}).items()}
    if set(saved) - set(roles):
        raise ValueError("Unknown persisted role")
    record = {**previous, "owner": owner, "base": base, "state": "generating",
              "roles": saved}
    if previous.get("state") == "interrupted" and "roles" not in previous:
        record.update(legacy_recovered=True, legacy_owner=previous.get("owner"))
    def persist(state=None):
        if state:
            record["state"] = state
        ledger.save(mission, {**record, "roles": {k: dict(v) for k, v in saved.items()}})

    # A running marker from a previous completed/aborted runner is ambiguous.
    # Never repeat that possibly billed call automatically.
    for value in saved.values():
        if value["status"] == "running":
            value["status"] = "uncertain"
    pending = [name for name in roles if name not in saved or
               (saved[name]["status"] == "retry" and saved[name]["attempts"] < MAX_ATTEMPTS)]
    if any(v["status"] in {"uncertain", "failed"} for v in saved.values()):
        persist("role_failed")
        return "role_failed"
    if pending:
        for name in pending:
            saved[name] = {"status": "running", "attempts": saved.get(name, {}).get("attempts", 0) + 1}
        # Commit the whole launch reservation before making any provider calls.
        persist()
        def checkpoint(name, result):
            current = saved[name]
            if result["status"] == "passed":
                cases = sanitize(result["result"])
                if cases:
                    saved[name] = {**current, "status": "passed", "cases": cases}
                else:
                    saved[name] = {**current, "status": "retry" if current["attempts"] < MAX_ATTEMPTS else "failed",
                                   "reason": "invalid_fixture"}
            else:
                timeout = result.get("error_type") in {"TimeoutExpired", "TimeoutError"}
                saved[name] = {**current, "status": "retry" if timeout and current["attempts"] < MAX_ATTEMPTS else "failed",
                               "reason": "timeout" if timeout else "provider_failure"}
            persist()
        run_roles({name: lambda name=name: invoke(name) for name in pending}, on_result=checkpoint)
    if any(v["status"] in {"failed", "uncertain"} for v in saved.values()):
        persist("role_failed")
        return "role_failed"
    if any(v["status"] == "retry" for v in saved.values()):
        persist("retry_roles")
        return "retry_roles"
    if set(saved) != set(roles) or any(v["status"] != "passed" for v in saved.values()):
        persist("role_failed")
        return "role_failed"
    novel = sorted({raw for v in saved.values() for raw in v["cases"]}.difference(seeds))
    cases = [*seeds, *novel[:20]]
    if len(novel) < 2 or not verify(cases):
        persist("validation_failed")
        return "validation_failed"
    record["cases"] = cases
    persist("generated")
    return "generated"
