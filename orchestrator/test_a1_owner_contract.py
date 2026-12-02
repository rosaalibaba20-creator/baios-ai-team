import unittest
from xml.etree.ElementTree import Element, SubElement
from a1_owner_contract import CORE_BASE, PATH, CASE, acceptance_args, verify_report

class A1OwnerContractTests(unittest.TestCase):
    def report(self):
        root = Element("testsuite")
        for backend in ("memory", "postgres"):
            SubElement(root, "testcase", classname="tests.tests.test_customer_club", name=CASE+"["+backend+"]")
        return root
    def test_scope(self):
        self.assertIn(PATH+"::"+CASE, acceptance_args(CORE_BASE))
        with self.assertRaises(ValueError):
            acceptance_args("main")
    def test_both_backends(self):
        self.assertTrue(verify_report(self.report()))
    def test_missing_backend(self):
        root = self.report()
        root.remove(root[0])
        self.assertFalse(verify_report(root))
    def test_failed_or_wrong_evidence(self):
        for tag in ("failure","error","skipped"):
            root = self.report()
            SubElement(root[0], tag)
            self.assertFalse(verify_report(root))
        root = self.report()
        root[0].set("classname","other")
        self.assertFalse(verify_report(root))
