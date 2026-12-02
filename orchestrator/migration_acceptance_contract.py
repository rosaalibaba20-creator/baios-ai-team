"""Dormant migration acceptance plan bound to the reviewed Core v8 baseline.

Real PostgreSQL required. No production URL, provider invocation or schema edits.
The selected tests are maintained in Core; this contract does not generate SQL.
"""
from types import MappingProxyType

CORE_BASE = "82e17e0881ef7a1d8114281f4f8babe7a77a6574"
ACCEPTANCE = MappingProxyType({
    "schema": "tests/tests/test_postgres_schema.py",
    "restore": "tests/tests/test_postgres_restore.py",
})
REQUIRED = frozenset({
    "test_empty_schema_is_versioned_and_can_be_migrated_twice",
    "test_migration_adopts_legacy_schema_with_existing_data",
    "test_failed_migration_rolls_back_ddl_and_version_history",
    "test_two_migration_runners_record_one_version",
    "test_logical_restore_preserves_contracts_audit_and_delivery",
    "test_failed_logical_restore_rolls_back_and_same_archive_can_be_retried",
    "test_customer_club_restore_preserves_activity_and_monitoring",
})

def acceptance_args(base):
    if base != CORE_BASE:
        raise ValueError("Migration acceptance baseline mismatch")
    return ["-m", "pytest", "-q", "-m", "postgres", *ACCEPTANCE.values(),
            "--junitxml=migration-acceptance.xml"]

def verify_report(root):
    cases = root.findall(".//testcase")
    names = {case.get("name", "").split("[", 1)[0] for case in cases}
    if not cases or not REQUIRED.issubset(names):
        return False
    return all(not any(case.find(tag) is not None
                       for tag in ("failure", "error", "skipped")) for case in cases)
