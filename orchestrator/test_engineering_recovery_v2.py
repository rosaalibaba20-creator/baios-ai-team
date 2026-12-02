import unittest
import subprocess
from unittest.mock import patch
from engineering_cycle import advance_engineering
from roadmap_queue import select_roadmap

class Ledger:
    def __init__(self, record):
        self.records = {"club-report-summary": record}
    def save(self, mission, record):
        self.records[mission] = record

class RecoveryTests(unittest.TestCase):
    def test_failed_batch_is_bounded_and_quarantined(self):
        task = {"id": "club-report-summary", "gate": "engineering",
                "execution": "enabled", "status": "planned", "allowed_paths": ["x.py"], "spec": "synthetic"}
        ledger = Ledger({"state": "validation_failed"})
        calls = []
        def generate(spec, paths, call_id):
            calls.append(call_id)
            return {"x.py": "pass"}
        def validate(*args):
            return False, "Independent acceptance failed"
        self.assertEqual(select_roadmap({"missions": [task]}, ledger.records, {task["id"]}), task)
        with patch("engineering_cycle.reviewed_manifest", side_effect=lambda x: x):
            self.assertEqual(advance_engineering(task, ledger, None, [1, 1], None, "base", "image", generate, validate), "quarantined")
            self.assertEqual(ledger.records[task["id"]]["last_failure"], "acceptance")
            self.assertEqual(advance_engineering(task, ledger, None, [2, 1], None, "base", "image", generate, validate), "quarantined")
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(set(calls)), 2)
        self.assertIsNone(select_roadmap({"missions": [task]}, ledger.records, {task["id"]}))

    def test_successful_recovery_checkpoints_candidate(self):
        task = {"id": "club-report-summary", "gate": "engineering",
                "execution": "enabled", "allowed_paths": ["x.py"], "spec": "synthetic"}
        ledger = Ledger({"state": "validation_failed"})
        with patch("engineering_cycle.reviewed_manifest", side_effect=lambda x: x):
            result = advance_engineering(task, ledger, None, [3, 1], None, "base", "image",
                                         lambda *args: {"x.py": "pass"}, lambda *args: (True, ""))
        self.assertEqual(result, "awaiting_core_branch")
        self.assertEqual(ledger.records[task["id"]]["state"], "generated")
        self.assertEqual(ledger.records[task["id"]]["recovery_batches"], 1)

    def test_interrupted_recovery_never_replays_provider(self):
        task = {"id": "club-report-summary", "gate": "engineering",
                "execution": "enabled", "allowed_paths": ["x.py"], "spec": "synthetic"}
        ledger = Ledger({"state": "generating", "owner": [3, 1], "recovery_batches": 1})
        ledger.previous_finished = lambda *args: True
        def forbidden(*args):
            self.fail("Interrupted provider request must not be replayed")
        self.assertEqual(advance_engineering(task, ledger, None, [4, 1], None, "base", "image",
                                             forbidden, forbidden), "interrupted")
        self.assertEqual(ledger.records[task["id"]]["recovery_batches"], 1)

    def test_ambiguous_provider_failure_stops_without_retry(self):
        task = {"id": "club-report-summary", "gate": "engineering",
                "execution": "enabled", "allowed_paths": ["x.py"], "spec": "synthetic"}
        for error in (subprocess.TimeoutExpired("synthetic", 1), OSError("synthetic"), RuntimeError("synthetic"), subprocess.CalledProcessError(1, "synthetic")):
            with self.subTest(error=type(error).__name__):
                ledger = Ledger({"state": "validation_failed"})
                calls = []
                def generate(*args):
                    calls.append(args[-1])
                    raise error
                def forbidden(*args):
                    self.fail("Ambiguous proposal must not reach validation")
                self.assertEqual(advance_engineering(task, ledger, None, [5, 1], None, "base", "image",
                                                     generate, forbidden), "interrupted")
                self.assertEqual(ledger.records[task["id"]]["last_failure"], "ambiguous_execution")
                self.assertEqual(advance_engineering(task, ledger, None, [6, 1], None, "base", "image",
                                                     generate, forbidden), "interrupted")
                self.assertEqual(len(calls), 1)
