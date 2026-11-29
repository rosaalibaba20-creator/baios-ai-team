import tempfile
import unittest
from pathlib import Path
from paid_role_batch import execute_batch

class PaidRoleBatchTests(unittest.TestCase):
    def test_duplicate_and_independent_role(self):
        with tempfile.TemporaryDirectory() as d:
            result = execute_batch(Path(d)/"budget.db",
                {"a": ("same", 100, "one"), "b": ("same", 100, "two"),
                 "c": ("other", 100, "three")}, lambda p: p,
                verified_provider_cap=True)
            self.assertEqual(result["c"]["result"], "three")
            self.assertEqual(sum(v["status"] == "passed" for v in result.values()), 2)

    def test_unverified_cap(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                execute_batch(Path(d)/"budget.db", {"a": ("id", 100, "prompt")},
                              lambda p: self.fail("Unexpected invocation"))
