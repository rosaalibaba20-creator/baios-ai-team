import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from isolated_validation import validate_isolated

class IsolatedValidationTests(unittest.TestCase):
    def test_container_arguments_and_zero_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = Path(tmp)
            (core / "src").mkdir()
            (core / "tests").mkdir()
            path = "tests/tests/test_baios_engineering_example.py"
            runner = Mock(return_value=Mock(returncode=0, stderr=b"Ran 0 tests"))
            result = validate_isolated(core, {path: "x=1"}, {path}, "python@sha256:" + "a"*64, runner)
            self.assertFalse(result[0])
            args = runner.call_args.args[0]
            for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never"):
                self.assertIn(flag, args)
            self.assertNotIn("ASTRA_API_KEY", " ".join(args))

    def test_bad_digest_rejected(self):
        path = "tests/tests/test_example.py"
        with self.assertRaises(ValueError):
            validate_isolated(Path("."), {path: "x=1"}, {path}, "python@sha256:" + "z"*64)

    def test_candidate_success_cannot_replace_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = Path(tmp)
            (core / "src").mkdir()
            (core / "tests").mkdir()
            path = "src/domains/customer_club/report_summary.py"
            changes = {path: "def summarize_counts(a,b): return {}"}
            runner = Mock(side_effect=[
                Mock(returncode=0, stderr=b"Ran 1 test"),
                Mock(returncode=1, stdout=b""),
            ])
            self.assertFalse(validate_isolated(core, changes, {path}, "python@sha256:" + "a"*64, runner)[0])
            self.assertEqual(runner.call_count, 2)

    def test_unrecognized_source_mission_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = Path(tmp)
            (core / "src").mkdir()
            (core / "tests").mkdir()
            path = "src/domains/customer_club/other.py"
            runner = Mock(return_value=Mock(returncode=0, stderr=b"Ran 1 test"))
            self.assertFalse(validate_isolated(core, {path: "x=1"}, {path}, "python@sha256:" + "a"*64, runner)[0])
