import unittest
from xml.etree.ElementTree import Element, SubElement
from event_envelope_contract import CORE_BASE, REQUIRED, acceptance_args, verify_report

class EventEnvelopeContractTests(unittest.TestCase):
    def report(self):
        root = Element("testsuite")
        for module, name in sorted(REQUIRED):
            SubElement(root, "testcase", classname="tests.tests."+module, name=name)
        return root
    def test_pinned_scope(self):
        self.assertEqual(len([x for x in acceptance_args(CORE_BASE) if "::" in x]), 8)
        with self.assertRaises(ValueError):
            acceptance_args("main")
    def test_complete_report(self):
        self.assertTrue(verify_report(self.report()))
    def test_missing_or_wrong_suite(self):
        root = self.report()
        root.remove(root[0])
        self.assertFalse(verify_report(root))
        root = self.report()
        root[0].set("classname", "other")
        self.assertFalse(verify_report(root))
    def test_reject_failed_skipped_and_error(self):
        for tag in ("failure","skipped","error"):
            with self.subTest(tag=tag):
                root = self.report()
                SubElement(root[0], tag)
                self.assertFalse(verify_report(root))
