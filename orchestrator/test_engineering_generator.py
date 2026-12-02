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

    def test_publication_policy_is_explicit_in_source_mission_prompt(self):
        import json
        from publication_review import SOURCE, TEST, reviewed_manifest
        source = (
            'def summarize_counts(new_members, returning_members):\n'
            '    if type(new_members) is not int or type(returning_members) is not int:\n'
            '        raise ValueError("Invalid counts")\n'
            '    if new_members < 0 or returning_members < 0:\n'
            '        raise ValueError("Invalid counts")\n'
            '    return {"new_members": new_members, "returning_members": returning_members}\n'
        )
        provider = Mock(return_value=json.dumps({SOURCE: source, TEST: "pass"}))
        result = generate_patch("Synthetic counts", {SOURCE, TEST}, "test", provider)
        prompt = provider.call_args.args[0]
        for required in ("Mandatory publication policy", "no imports, annotations",
                         "Only type() and ValueError() calls", "Invalid counts",
                         "Return both approved complete files"):
            self.assertIn(required, prompt)
        self.assertIsNotNone(reviewed_manifest(result))

    def test_policy_not_injected_for_unrelated_paths(self):
        path = "tests/tests/test_example.py"
        provider = Mock(return_value='{"tests/tests/test_example.py":"x=1"}')
        generate_patch("Synthetic", {path}, "test", provider)
        self.assertNotIn("Mandatory publication policy", provider.call_args.args[0])
