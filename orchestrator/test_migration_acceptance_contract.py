import unittest
from xml.etree.ElementTree import Element, SubElement
from migration_acceptance_contract import CORE_BASE, REQUIRED, acceptance_args, verify_report

class MigrationAcceptanceContractTests(unittest.TestCase):
    def report(self):
        root = Element("testsuite")
        for name in sorted(REQUIRED):
            SubElement(root, "testcase", name=name)
        return root
    def test_pinned_base_and_exact_test_scope(self):
        args = acceptance_args(CORE_BASE)
        self.assertIn("tests/tests/test_postgres_schema.py", args)
        self.assertIn("tests/tests/test_postgres_restore.py", args)
        with self.assertRaises(ValueError):
            acceptance_args("main")
    def test_complete_success(self):
        self.assertTrue(verify_report(self.report()))
    def test_missing_required_case(self):
        root = self.report()
        root.remove(root[0])
        self.assertFalse(verify_report(root))
    def test_skip_error_or_failure_rejected(self):
        for tag in ("skipped", "error", "failure"):
            with self.subTest(tag=tag):
                root = self.report()
                SubElement(root[0], tag)
                self.assertFalse(verify_report(root))
