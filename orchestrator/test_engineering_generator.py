import unittest
from unittest.mock import Mock
from engineering_generator import generate_patch

class EngineeringGeneratorTests(unittest.TestCase):
    def test_valid_proposal(self):
        path = "tests/tests/test_example.py"
        provider = Mock(return_value='{"tests/tests/test_example.py":"x=1"}')
        self.assertEqual(generate_patch("Synthetic example", {path}, "test", provider), {path: "x=1"})

    def test_duplicate_and_outside_scope(self):
        path = "tests/tests/test_example.py"
        for raw in ('{"tests/tests/test_example.py":"x=1","tests/tests/test_example.py":"x=2"}',
                    '{"src/domains/customer_club/report.py":"x=1"}'):
            with self.assertRaises(ValueError):
                generate_patch("Synthetic example", {path}, "test", Mock(return_value=raw))

    def test_complete_fenced_proposal(self):
        path = "tests/tests/test_example.py"
        for raw in ('```json\n{"tests/tests/test_example.py":"x=1"}\n```',
                    '```\r\n{"tests/tests/test_example.py":"x=1"}\r\n```'):
            self.assertEqual(generate_patch("Synthetic", {path}, "test",
                Mock(return_value=raw)), {path: "x=1"})

    def test_no_prose_or_multiple_fences(self):
        path = "tests/tests/test_example.py"
        obj = '{"tests/tests/test_example.py":"x=1"}'
        fence = "```json\n" + obj + "\n```"
        for raw in ("Here is the proposal:\n" + fence, fence + "\n" + fence,
                    fence + "\nDone", "```json\n" + obj, None, " " * 12001):
            with self.subTest(raw=type(raw).__name__):
                with self.assertRaises(ValueError):
                    generate_patch("Synthetic", {path}, "test", Mock(return_value=raw))

    def test_missing_mission_file(self):
        paths = {"tests/tests/test_example.py", "src/domains/customer_club/report.py"}
        with self.assertRaises(ValueError):
            generate_patch("Synthetic", paths, "test",
                           Mock(return_value='{"tests/tests/test_example.py":"x=1"}'))

    def test_fenced_duplicate_keys_still_rejected(self):
        raw = '```json\n{"tests/tests/test_example.py":"x=1","tests/tests/test_example.py":"x=2"}\n```'
        with self.assertRaises(ValueError):
            generate_patch("Synthetic", {"tests/tests/test_example.py"}, "test", Mock(return_value=raw))
