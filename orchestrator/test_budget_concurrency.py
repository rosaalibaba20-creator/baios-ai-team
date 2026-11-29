"""Regression tests for shared-ledger concurrency; no provider calls."""
import concurrent.futures
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from live_budget import reserve


class ConcurrentBudgetTests(unittest.TestCase):
    def test_parallel_workers_cannot_exceed_daily_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.db"
            self.assertTrue(reserve(path, "seed", 1000, verified_provider_cap=True))
            barrier = threading.Barrier(12)
            def worker(i):
                barrier.wait(timeout=10)
                return reserve(path, f"worker-{i}", 1000, verified_provider_cap=True)
            with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
                accepted = list(pool.map(worker, range(12)))
            self.assertEqual(sum(accepted), 9)
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute("SELECT SUM(cents) FROM reservations").fetchone()[0], 10000)
            self.assertFalse(reserve(path, "after-restart", 1, verified_provider_cap=True))

    def test_parallel_duplicate_id_is_charged_once(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.db"
            self.assertTrue(reserve(path, "seed", 1, verified_provider_cap=True))
            barrier = threading.Barrier(8)
            def worker(_):
                barrier.wait(timeout=10)
                return reserve(path, "same-request", 500, verified_provider_cap=True)
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(sum(pool.map(worker, range(8))), 1)
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute("SELECT SUM(cents) FROM reservations").fetchone()[0], 501)
