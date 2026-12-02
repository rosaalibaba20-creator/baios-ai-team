import unittest
from role_matrix_contract import TEST_PATH, TRUSTED_TEST, reviewed_role_manifest
from mission_contracts import CONTRACTS

class RoleMatrixContractTests(unittest.TestCase):
    def test_exact_reviewed_manifest(self):
        self.assertEqual(reviewed_role_manifest({TEST_PATH: TRUSTED_TEST}), {TEST_PATH: TRUSTED_TEST})
        for value in ({}, {TEST_PATH: "import os"}, {TEST_PATH: TRUSTED_TEST, "src/extra.py": "pass"}):
            with self.subTest(value=value):
                self.assertIsNone(reviewed_role_manifest(value))
    def test_syntax_and_dormant_execution(self):
        compile(TRUSTED_TEST, TEST_PATH, "exec")
        self.assertNotIn("role-matrix", CONTRACTS)
