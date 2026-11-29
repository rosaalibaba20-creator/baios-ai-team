import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from mission_ledger import MissionLedger

class MissionLedgerTests(unittest.TestCase):
    def test_parallel_claim_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "missions.db"
            ledger = MissionLedger(path)
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda i: ledger.claim("task", str(i)), range(16)))
            self.assertEqual(sum(results), 1)
            owner = str(results.index(True))
            restarted = MissionLedger(path)
            self.assertEqual(restarted.read("task"), (owner, "running"))
            self.assertFalse(restarted.claim("task", "other"))
            self.assertFalse(restarted.finish("task", "other", "passed"))
            self.assertTrue(restarted.finish("task", owner, "passed"))
            self.assertFalse(restarted.finish("task", owner, "failed"))
            self.assertEqual(ledger.read("task"), (owner, "passed"))
    def test_invalid_input(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = MissionLedger(Path(d) / "missions.db")
            with self.assertRaises(ValueError):
                ledger.claim("", "worker")
            with self.assertRaises(ValueError):
                ledger.finish("task", "worker", "running")
