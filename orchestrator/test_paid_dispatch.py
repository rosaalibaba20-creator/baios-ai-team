import tempfile
import unittest
from pathlib import Path
from paid_dispatch import dispatch

class DispatchTests(unittest.TestCase):
    def test_failure_retains_reservation_and_blocks_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "budget.db"
            calls = []
            def fail():
                calls.append(1)
                raise TimeoutError()
            with self.assertRaises(TimeoutError):
                dispatch(path, "request", 100, fail, verified_provider_cap=True)
            with self.assertRaises(RuntimeError):
                dispatch(path, "request", 100, fail, verified_provider_cap=True)
            self.assertEqual(calls, [1])

    def test_unverified_cap_never_invokes(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                dispatch(Path(d) / "budget.db", "request", 100,
                         lambda: self.fail("Unexpected provider invocation"))

    def test_success_and_exhaustion(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "budget.db"
            self.assertEqual(dispatch(path, "first", 10000, lambda: "ok",
                                      verified_provider_cap=True), "ok")
            with self.assertRaises(RuntimeError):
                dispatch(path, "second", 1, lambda: self.fail("Over budget"),
                         verified_provider_cap=True)

    def test_parallel_dispatch_invokes_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier, Lock
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "budget.db"
            barrier = Barrier(8)
            lock = Lock()
            calls = []
            def invoke():
                with lock:
                    calls.append(1)
                return "ok"
            def worker(_):
                barrier.wait(timeout=10)
                try:
                    return dispatch(path, "shared", 100, invoke,
                                    verified_provider_cap=True)
                except RuntimeError:
                    return "blocked"
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(worker, range(8)))
            self.assertEqual(results.count("ok"), 1)
            self.assertEqual(results.count("blocked"), 7)
            self.assertEqual(calls, [1])
