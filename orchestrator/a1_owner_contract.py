"""Pinned A1 Owner read-only recommendation acceptance on the existing Core."""
from migration_acceptance_contract import CORE_BASE
PATH = "tests/tests/test_customer_club.py"
CASE = "test_owner_recommendation_compares_activity_and_audits_access"

def acceptance_args(base):
    if base != CORE_BASE:
        raise ValueError("A1 Owner baseline mismatch")
    return ["-m", "pytest", "-q", PATH + "::" + CASE, "--junitxml=a1-owner-acceptance.xml"]

def verify_report(root):
    cases = root.findall(".//testcase")
    return len(cases) == 2 and {c.get("name") for c in cases} == {
        CASE + "[memory]", CASE + "[postgres]"
    } and all(c.get("classname") == "tests.tests.test_customer_club"
              and all(c.find(tag) is None for tag in ("failure", "error", "skipped"))
              for c in cases)
