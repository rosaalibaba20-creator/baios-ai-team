import unittest
from threading import Barrier
from role_batch import run_roles

class RoleBatchTests(unittest.TestCase):
    def test_parallel_and_failure_isolation(self):
        barrier = Barrier(3)
        def good():
            barrier.wait(timeout=5)
            return "ok"
        def bad():
            barrier.wait(timeout=5)
            raise RuntimeError("private details")
        result = run_roles({"architect": good, "tester": good, "reviewer": bad}, 3)
        self.assertEqual(result["architect"], {"status": "passed", "result": "ok"})
        self.assertEqual(result["tester"]["status"], "passed")
        self.assertEqual(result["reviewer"], {"status": "failed", "error_type": "RuntimeError"})
    def test_validation_before_execution(self):
        with self.assertRaises(ValueError):
            run_roles({"valid": lambda: self.fail("unexpected"), "invalid": None})
        with self.assertRaises(ValueError):
            run_roles({}, 0)
    def test_empty(self):
        self.assertEqual(run_roles({}), {})
