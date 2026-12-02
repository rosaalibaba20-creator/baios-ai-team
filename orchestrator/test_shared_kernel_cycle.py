import unittest
from unittest.mock import Mock
from shared_kernel_cycle import CORE_BASE, MISSION, PREDECESSORS, advance_shared_kernel, advance_or_observe

class Ledger:
    def __init__(self, records=None):
        self.records = dict(records or {})
        self.writes = []
    def save(self, mission, record):
        self.records[mission] = record
        self.writes.append((mission, record.copy()))

class SharedKernelCycleTests(unittest.TestCase):
    def ledger(self):
        return Ledger({m: {"state": "passed"} for m in PREDECESSORS})
    def run_mission(self, ledger, validate, base=CORE_BASE):
        return advance_shared_kernel(ledger, [1, 1], "core", base, "image", validate)
    def test_durable_acceptance_then_no_replay(self):
        ledger = self.ledger()
        def validate(*args):
            self.assertEqual(ledger.records[MISSION]["state"], "offline_running")
            return True, "ok"
        mock = Mock(side_effect=validate)
        self.assertEqual(self.run_mission(ledger, mock), "offline_passed")
        self.assertEqual(self.run_mission(ledger, mock), "already_recorded")
        self.assertEqual(mock.call_count, 1)
        self.assertEqual(len(ledger.writes), 2)
    def test_predecessor_and_base_gate(self):
        mock = Mock()
        self.assertEqual(self.run_mission(Ledger(), mock), "waiting_for_predecessor")
        self.assertEqual(self.run_mission(self.ledger(), mock, "other"), "head_changed")
        mock.assert_not_called()
    def test_failure_and_interruption_are_not_replayed(self):
        for validate, expected, stored in (
            (Mock(return_value=(False,"failed")), "offline_failed", "offline_failed"),
            (Mock(side_effect=RuntimeError("private")), "interrupted", "offline_interrupted"),
        ):
            ledger = self.ledger()
            self.assertEqual(self.run_mission(ledger, validate), expected)
            self.assertEqual(ledger.records[MISSION]["state"], stored)
            self.assertEqual(self.run_mission(ledger, validate), "already_recorded")
            self.assertEqual(validate.call_count, 1)
    def test_existing_running_checkpoint_blocks_replay(self):
        ledger = self.ledger()
        ledger.records[MISSION] = {"state": "offline_running"}
        mock = Mock()
        self.assertEqual(self.run_mission(ledger, mock), "already_recorded")
        mock.assert_not_called()

    def test_scheduler_observation_never_replays_terminal_or_incomplete_receipts(self):
        for stored, expected in (
            ("offline_passed", "offline_passed"),
            ("offline_failed", "offline_failed"),
            ("offline_interrupted", "offline_interrupted"),
            ("offline_running", "offline_interrupted"),
        ):
            with self.subTest(stored=stored):
                ledger = self.ledger()
                ledger.records[MISSION] = {"state": stored, "base": CORE_BASE}
                validate = Mock()
                self.assertEqual(advance_or_observe(ledger,[1,1],"core",CORE_BASE,"image",validate),expected)
                validate.assert_not_called()
                self.assertEqual(ledger.writes, [])
    def test_scheduler_observation_rejects_alternate_receipt_and_changed_core(self):
        ledger = self.ledger()
        validate = Mock()
        ledger.records["shared-kernel-validation-v1"] = {"state": "offline_passed", "base": CORE_BASE}
        self.assertEqual(advance_or_observe(ledger,[1,1],"core",CORE_BASE,"image",validate),"offline_interrupted")
        ledger.records.pop("shared-kernel-validation-v1")
        ledger.records[MISSION] = {"state": "offline_passed", "base": CORE_BASE}
        self.assertEqual(advance_or_observe(ledger,[1,1],"core","changed","image",validate),"head_changed")
        validate.assert_not_called()
