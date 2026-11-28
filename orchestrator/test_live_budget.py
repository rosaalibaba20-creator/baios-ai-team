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
            self.assertTrue(reserve(p, "one", 6000, verified_provider_cap=True))
            self.assertFalse(reserve(p, "one", 100, verified_provider_cap=True))
            self.assertFalse(reserve(p, "two", 4001, verified_provider_cap=True))
            self.assertTrue(reserve(p, "three", 4000, verified_provider_cap=True))
            self.assertFalse(reserve(p, "four", 1, verified_provider_cap=True))

    def test_total_limit(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "budget.db"
            self.assertTrue(reserve(p, "old", 10000, verified_provider_cap=True))
            with sqlite3.connect(p) as db:
                db.execute("UPDATE reservations SET day='2000-01-01'")
                db.execute("INSERT INTO reservations VALUES ('older','2000-01-02',10000)")
            self.assertFalse(reserve(p, "over", 9964, verified_provider_cap=True))
            self.assertTrue(reserve(p, "remaining", 9963, verified_provider_cap=True))
