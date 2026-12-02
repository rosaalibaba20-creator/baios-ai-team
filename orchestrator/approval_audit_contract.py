"""Approval/audit regression gate for existing human confirmation flow.

This verifies the existing insurance reference flow, not a generic approval engine.
No live business data or provider calls.
"""
from migration_acceptance_contract import CORE_BASE

HTTP = "tests/tests/test_http_api.py"
INSURANCE = "tests/tests/test_insurance_renewals.py"
REQUIRED = frozenset({
    (INSURANCE, "test_daily_renewals_requires_human_confirmation_and_records_one_event"),
    (INSURANCE, "test_failed_outbox_rolls_back_confirmation_and_allows_retry"),
    (INSURANCE, "test_commit_failure_keeps_insurance_confirmation_retriable_and_audited"),
    (INSURANCE, "test_concurrent_human_confirmations_keep_first_actor_and_one_outbox_message"),
    (HTTP, "test_audit_keeps_authorization_and_operation_outcome"),
    (HTTP, "test_failed_audit_outcome_keeps_business_result"),
    (HTTP, "test_postgres_audit_outcome_failure_keeps_commit_and_replay_safe"),
    (HTTP, "test_http_audit_failure_denies_new_business_actions"),
})

def acceptance_args(base):
    if base != CORE_BASE:
        raise ValueError("Approval audit baseline mismatch")
    return ["-m", "pytest", "-q",
            *(path + "::" + name for path, name in sorted(REQUIRED)),
            "--junitxml=approval-audit-acceptance.xml"]

def verify_report(root):
    cases = root.findall(".//testcase")
    expected = {(path[:-3].replace("/", "."), name) for path, name in REQUIRED}
    observed = {(case.get("classname"), case.get("name", "").split("[", 1)[0]) for case in cases}
    if not cases or observed != expected:
        return False
    return all(not any(case.find(tag) is not None
                       for tag in ("failure", "error", "skipped")) for case in cases)
