"""Dormant deterministic test-only contract for club-consent.

Not registered or enabled. No model-generated Python, provider calls,
production data, or modification of Core source is permitted here.
"""
TEST_PATH = "tests/tests/test_baios_engineering_consent_boundary.py"
TRUSTED_TEST = """import unittest
from unittest.mock import Mock
from uuid import UUID
from application.use_cases.customer_club import CustomerClub, MembershipConsentRequired

class ConsentBoundaryTests(unittest.TestCase):
    def test_reject_non_true_before_dependencies(self):
        for consent in (False, None, 0, 1, "true", "false", [], {}):
            with self.subTest(consent=consent):
                repo, uow, outbox = Mock(), Mock(), Mock()
                club = CustomerClub(repo, uow, outbox)
                with self.assertRaises(MembershipConsentRequired):
                    club.enroll("09000000001", None, consent=consent,
                                request_id=UUID(int=1))
                for dependency in (repo, uow, outbox):
                    self.assertEqual(dependency.mock_calls, [])
"""

def reviewed_consent_manifest(changes):
    # Exact trusted test only: no untrusted text may enter the public ledger.
    if type(changes) is not dict or set(changes) != {TEST_PATH}:
        return None
    if changes[TEST_PATH] != TRUSTED_TEST:
        return None
    return {TEST_PATH: TRUSTED_TEST}
