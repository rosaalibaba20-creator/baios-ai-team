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

class IntegratedRecoveryTests(unittest.TestCase):
    def test_queue_resumes_only_timed_out_tester(self):
        import json
        from pathlib import Path
        from unittest.mock import Mock
        from scheduled_engine import advance
        task = {"id":"CORE-CLUB-PERSIAN-MIXED","profile":"persian_mixed","after":None}
        ledger = Ledger()
        publisher = Mock()
        publisher.publish.return_value = {"url":"pr", "head":"head", "branch":"branch","pr":1}
        calls = []
        def provider(prompt, **kwargs):
            role = kwargs["call_id"].rsplit("-",1)[-1]
            calls.append(role)
            if role == "tester" and calls.count("tester") == 1:
                raise TimeoutError()
            return json.dumps(["۰9000000071","۰9000000072"])
        def cycle(owner):
            return advance([task], ledger, publisher, owner, Path("."), "base",
                           verify=lambda *args: (True,""), durable=True, provider=provider)
        self.assertEqual(cycle([1,1])[1], "retry_roles")
        publisher.publish.assert_not_called()
        self.assertEqual(cycle([2,1]), (task["id"],"awaiting_ci","pr"))
        self.assertEqual(calls.count("tester"),2)
        self.assertTrue(all(calls.count(r)==1 for r in ("architect","developer","reviewer")))
        self.assertEqual(ledger.records[task["id"]]["state"],"awaiting_ci")
    def test_legacy_recovery_is_scoped(self):
        from scheduled_engine import parse_queue
        with self.assertRaises(ValueError):
            parse_queue([{"id":"CORE-CLUB-OTHER","profile":"persian_mixed",
                          "after":None,"recover_legacy":True}])
    def test_public_checkpoint_sanitizes_model_output(self):
        import json
        from scheduled_engine import sanitize_role_output
        values = ["۰9000000071","091234567۸۹","private payload"]
        self.assertEqual(sanitize_role_output(json.dumps(values),"persian_mixed"),["۰9000000071"])
