import unittest
from shared_kernel_contract import TEST_PATH, TRUSTED_TEST, reviewed_shared_manifest
from mission_contracts import CONTRACTS

class SharedKernelContractTests(unittest.TestCase):
    def test_exact_manifest_only(self):
        self.assertEqual(reviewed_shared_manifest({TEST_PATH: TRUSTED_TEST}), {TEST_PATH: TRUSTED_TEST})
        for candidate in ({}, {TEST_PATH: "import os"}, {TEST_PATH: TRUSTED_TEST, "src/other.py": "pass"}):
            with self.subTest(candidate=candidate):
                self.assertIsNone(reviewed_shared_manifest(candidate))
    def test_syntax_and_disabled_execution(self):
        compile(TRUSTED_TEST, TEST_PATH, "exec")
        self.assertNotIn("shared-kernel", CONTRACTS)
