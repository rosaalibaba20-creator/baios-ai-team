import unittest
from consent_boundary_contract import TEST_PATH, TRUSTED_TEST, reviewed_consent_manifest
from mission_contracts import CONTRACTS

class DormantConsentContractTests(unittest.TestCase):
    def test_exact_trusted_manifest(self):
        manifest = {TEST_PATH: TRUSTED_TEST}
        self.assertEqual(reviewed_consent_manifest(manifest), manifest)

    def test_untrusted_manifest_rejected(self):
        for manifest in ({}, {TEST_PATH: "import os"},
                         {TEST_PATH: TRUSTED_TEST, "src/extra.py": "pass"},
                         {TEST_PATH: TRUSTED_TEST + "\\n# extra"}):
            with self.subTest(manifest=manifest):
                self.assertIsNone(reviewed_consent_manifest(manifest))

    def test_not_registered_for_execution(self):
        self.assertNotIn("club-consent", CONTRACTS)

    def test_trusted_test_syntax(self):
        compile(TRUSTED_TEST, TEST_PATH, "exec")
