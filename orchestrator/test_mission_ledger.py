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

    def test_recovery_fences_previous_owner(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "missions.db"
            ledger = MissionLedger(path)
            self.assertTrue(ledger.claim("task", "attempt-1"))
            with self.assertRaises(ValueError):
                ledger.recover("task", "attempt-1", "attempt-2")
            restarted = MissionLedger(path)
            self.assertTrue(restarted.recover("task", "attempt-1", "attempt-2", confirmed_stopped=True))
            self.assertFalse(ledger.finish("task", "attempt-1", "passed"))
            self.assertFalse(ledger.recover("task", "attempt-1", "attempt-3", confirmed_stopped=True))
            self.assertTrue(restarted.finish("task", "attempt-2", "passed"))
            self.assertFalse(ledger.recover("task", "attempt-2", "attempt-3", confirmed_stopped=True))

    def test_parallel_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = MissionLedger(Path(d) / "missions.db")
            self.assertTrue(ledger.claim("task", "old"))
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda i: ledger.recover("task", "old", str(i), confirmed_stopped=True), range(16)))
            self.assertEqual(sum(results), 1)
            self.assertEqual(ledger.read("task"), (str(results.index(True)), "running"))
