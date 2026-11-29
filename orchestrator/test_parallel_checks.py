import unittest
from unittest.mock import patch
from subprocess import CompletedProcess, TimeoutExpired
from parallel_checks import run_checks

class ParallelChecksTests(unittest.TestCase):
    @patch("parallel_checks.subprocess.run")
    def test_both_checks_dispatched(self, run):
        run.return_value = CompletedProcess([], 0)
        result = run_checks(".")
        self.assertEqual(set(result), {"manager", "regression"})
        self.assertTrue(all(v["status"] == "passed" for v in result.values()))
        self.assertEqual(run.call_count, 2)

    @patch("parallel_checks.subprocess.run")
    def test_timeout_fails_closed(self, run):
        run.side_effect = TimeoutExpired("check", 120)
        self.assertTrue(all(v["status"] == "failed" for v in run_checks(".").values()))
