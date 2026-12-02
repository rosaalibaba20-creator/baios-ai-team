"""Pinned regression scope for existing event metadata and durable delivery.

This does not implement schema_version, correlation_id or causation_id.
"""
from migration_acceptance_contract import CORE_BASE

REQUIRED = frozenset({
    ("test_domain_event", "test_outbox_message_preserves_domain_event_identity_and_time"),
    ("test_domain_event", "test_contract_created_uses_shared_event_metadata"),
    ("test_outbox_processor", "test_outbox_processor_dispatches_pending_messages"),
    ("test_event_dispatcher_idempotency", "test_dispatcher_skips_duplicate_event"),
    ("test_postgres_outbox_integration", "test_postgres_processing_commit_failure_rolls_back_handler_and_delivery_state"),
    ("test_postgres_outbox_integration", "test_postgres_retry_reuses_id_after_independent_effect_commits"),
    ("test_postgres_outbox_integration", "test_postgres_retry_and_dead_letter_state_are_durable"),
    ("test_postgres_outbox_integration", "test_postgres_workers_skip_a_message_locked_by_another_worker"),
})

def acceptance_args(base):
    if base != CORE_BASE:
        raise ValueError("Event envelope baseline mismatch")
    return ["-m", "pytest", "-q",
            *(f"tests/tests/{module}.py::{name}" for module, name in sorted(REQUIRED)),
            "--junitxml=event-envelope-acceptance.xml"]

def verify_report(root):
    cases = root.findall(".//testcase")
    expected = {(f"tests.tests.{module}", name) for module, name in REQUIRED}
    observed = {(case.get("classname"), case.get("name", "").split("[", 1)[0]) for case in cases}
    return bool(cases) and observed == expected and all(
        case.find(tag) is None for case in cases for tag in ("failure", "error", "skipped")
    )
