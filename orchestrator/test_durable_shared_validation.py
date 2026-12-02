import unittest
from durable_shared_validation import CORE_BASE, MISSION, advance_shared_validation

class Ledger:
    def __init__(self):
        self.records = {"club-consent-probe-v1": {"state": "passed"}}
        self.history = []
    def save(self, mission, record):
        self.history.append(record.copy())
        self.records[mission] = record.copy()

class DurableSharedValidationTests(unittest.TestCase):
    def test_checkpoint_before_validation_and_no_replay(self):
        ledger = Ledger()
        calls = []
        def validate(*args):
            self.assertEqual(ledger.records[MISSION]["state"], "offline_running")
            calls.append(1)
            return True, ""
        args = (ledger,[123,1],None,CORE_BASE,"synthetic")
        self.assertEqual(advance_shared_validation(*args,validate=validate),"offline_passed")
        self.assertEqual(advance_shared_validation(*args,validate=validate),"already_recorded")
        self.assertEqual(calls,[1])
    def test_no_run_on_changed_base_or_missing_predecessor(self):
        ledger = Ledger()
        def forbidden(*args):
            self.fail("must not execute")
        self.assertEqual(advance_shared_validation(ledger,[1,1],None,"other","image",validate=forbidden),"head_changed")
        ledger.records.clear()
        self.assertEqual(advance_shared_validation(ledger,[1,1],None,CORE_BASE,"image",validate=forbidden),"waiting_for_predecessor")
        self.assertFalse(ledger.history)
    def test_exception_and_failed_validation_do_not_replay(self):
        def interrupted(*args):
            raise RuntimeError("synthetic")
        for validator, expected in ((interrupted,"offline_interrupted"),(lambda *a:(False,"synthetic"),"offline_failed")):
            ledger = Ledger()
            args = (ledger,[1,1],None,CORE_BASE,"image")
            self.assertEqual(advance_shared_validation(*args,validate=validator),expected)
            self.assertEqual(advance_shared_validation(*args,validate=validator),"already_recorded")
            self.assertEqual(len(ledger.history),2)
