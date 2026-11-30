import unittest
import subprocess
from copy import deepcopy
from durable_roles import advance_roles

class Ledger:
    def __init__(self, record=None):
        self.records = {"m": record} if record else {}
        self.history = []
    def save(self, mission, record):
        self.records[mission] = deepcopy(record)
        self.history.append(deepcopy(record))

class DurableRoleTests(unittest.TestCase):
    def setUp(self):
        self.task = {"id":"m"}
        self.roles = {"architect":"", "developer":"", "tester":"", "reviewer":""}
        self.calls = []
    def run_batch(self, ledger, invoke, owner=(1,1)):
        return advance_roles(self.task, ledger, list(owner), "base", self.roles,
                             invoke, lambda raw: raw if isinstance(raw,list) else [],
                             lambda cases: True, ["seed"])
    def test_timeout_resumes_only_failed_role(self):
        ledger = Ledger()
        def first(role):
            self.calls.append(role)
            if role == "tester":
                raise subprocess.TimeoutExpired("private", 420)
            return [role+"1", role+"2"]
        self.assertEqual(self.run_batch(ledger, first), "retry_roles")
        self.assertEqual(set(self.calls), set(self.roles))
        self.assertEqual(ledger.records["m"]["roles"]["tester"]["status"], "retry")
        self.assertTrue(any(r["roles"]["architect"]["status"]=="passed" for r in ledger.history))
        self.calls.clear()
        def second(role):
            self.calls.append(role)
            return ["t1","t2"]
        self.assertEqual(self.run_batch(ledger, second, (2,1)), "generated")
        self.assertEqual(self.calls, ["tester"])
        self.assertEqual(ledger.records["m"]["roles"]["tester"]["attempts"], 2)
    def test_second_timeout_stops_without_third_call(self):
        ledger = Ledger()
        def invoke(role):
            self.calls.append(role)
            if role == "tester":
                raise TimeoutError()
            return [role+"1",role+"2"]
        self.assertEqual(self.run_batch(ledger, invoke), "retry_roles")
        self.assertEqual(self.run_batch(ledger, invoke, (2,1)), "role_failed")
        self.assertEqual(self.run_batch(ledger, invoke, (3,1)), "role_failed")
        self.assertEqual(self.calls.count("tester"), 2)
    def test_ambiguous_running_is_never_replayed(self):
        ledger = Ledger({"state":"generating","roles":{"tester":{"status":"running","attempts":1}}})
        self.assertEqual(self.run_batch(ledger, lambda role: self.fail("unexpected call")), "role_failed")
        self.assertEqual(ledger.records["m"]["roles"]["tester"]["status"], "uncertain")
    def test_raw_provider_error_is_not_saved(self):
        ledger = Ledger()
        def invoke(role):
            raise RuntimeError("private error payload")
        self.assertEqual(self.run_batch(ledger, invoke), "role_failed")
        self.assertNotIn("private error payload", str(ledger.history))
    def test_legacy_owner_retained(self):
        ledger = Ledger({"state":"interrupted","owner":[9,1]})
        self.assertEqual(self.run_batch(ledger, lambda role: [role+"1",role+"2"]), "generated")
        self.assertEqual(ledger.records["m"]["legacy_owner"], [9,1])
        self.assertTrue(ledger.records["m"]["legacy_recovered"])
