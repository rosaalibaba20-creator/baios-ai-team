import tempfile
import unittest
from pathlib import Path
from live_budget import reserve

class BudgetTests(unittest.TestCase):
    def test_reservations(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "budget.db"
            with self.assertRaises(ValueError):
                reserve(p, "unverified", 100)
            self.assertTrue(reserve(p, "one", 300, verified_provider_cap=True))
            self.assertFalse(reserve(p, "one", 100, verified_provider_cap=True))
            self.assertFalse(reserve(p, "two", 201, verified_provider_cap=True))
            self.assertTrue(reserve(p, "three", 200, verified_provider_cap=True))
            self.assertFalse(reserve(p, "four", 1, verified_provider_cap=True))
