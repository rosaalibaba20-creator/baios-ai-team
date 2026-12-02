import unittest
from xml.etree.ElementTree import Element, SubElement
from approval_audit_contract import CORE_BASE, REQUIRED, acceptance_args, verify_report

class ApprovalAuditContractTests(unittest.TestCase):
    def report(self):
        root = Element("testsuite")
        for path, name in sorted(REQUIRED):
            SubElement(root, "testcase", classname=path[:-3].replace("/", "."), name=name)
        return root
    def test_exact_scope_and_baseline(self):
        args = acceptance_args(CORE_BASE)
        self.assertEqual({x for x in args if "::" in x}, {p+"::"+n for p,n in REQUIRED})
        with self.assertRaises(ValueError):
            acceptance_args("main")
    def test_complete_report(self):
        self.assertTrue(verify_report(self.report()))
    def test_missing_or_wrong_suite(self):
        root = self.report()
        root[0].set("classname","unexpected")
        self.assertFalse(verify_report(root))
        root = self.report()
        root.remove(root[0])
        self.assertFalse(verify_report(root))
    def test_failed_or_skipped_cases_rejected(self):
        for tag in ("failure","error","skipped"):
            with self.subTest(tag=tag):
                root = self.report()
                SubElement(root[0],tag)
                self.assertFalse(verify_report(root))
