import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from mission_cycle import cycle, recover_interrupted
from mission_ledger import MissionLedger

class MissionCycleTests(unittest.TestCase):
    def setUp(self):
        self.queue = {"tasks": [{"id": "TEAM-007", "status": "ready_for_live_test",
                                "kind": "synthetic_phone_validation"}]}
        self.roles = {r: {"status": "passed", "output": "example"}
                      for r in ("architect", "developer", "tester", "reviewer")}

    def test_persistent_result_and_no_duplicate(self):
        with tempfile.TemporaryDirectory() as root:
            execute = Mock(return_value=self.roles)
            self.assertEqual(cycle(self.queue, {}, root, "run-1", execute), ("TEAM-007", True))
            self.assertEqual(cycle(self.queue, {}, root, "run-2", execute), (None, False))
            execute.assert_called_once()
            self.assertEqual(json.loads((Path(root) / "TEAM-007.json").read_text()), self.roles)
            self.assertEqual(MissionLedger(Path(root) / "missions.sqlite").read("TEAM-007"), ("run-1", "passed"))

    def test_failure_recorded(self):
        with tempfile.TemporaryDirectory() as root:
            execute = Mock(side_effect=RuntimeError("provider unavailable"))
            with self.assertRaises(RuntimeError):
                cycle(self.queue, {}, root, "run-1", execute)
            self.assertEqual(MissionLedger(Path(root) / "missions.sqlite").read("TEAM-007"), ("run-1", "failed"))

    def test_unapproved_source_not_dispatched(self):
        with tempfile.TemporaryDirectory() as root:
            self.queue["tasks"][0]["kind"] = "private_source"
            execute = Mock()
            with self.assertRaises(ValueError):
                cycle(self.queue, {}, root, "run-1", execute)
            execute.assert_not_called()

    def test_recover_after_worker_exits_between_result_write_and_finish(self):
        with tempfile.TemporaryDirectory() as root:
            worker = """
import json
import os
import sys
from mission_cycle import cycle
from mission_ledger import MissionLedger

MissionLedger.finish = lambda *args: os._exit(17)
directory, queue, roles = sys.argv[1:]
cycle(json.loads(queue), {}, directory, 'original', lambda _: json.loads(roles))
"""
            exited = subprocess.run(
                [sys.executable, "-c", worker, root, json.dumps(self.queue), json.dumps(self.roles)],
                cwd=Path(__file__).resolve().parent,
                timeout=10,
            )
            self.assertEqual(exited.returncode, 17)
            ledger = MissionLedger(Path(root) / "missions.sqlite")
            self.assertEqual(ledger.read("TEAM-007"), ("original", "running"))
            with self.assertRaises(ValueError):
                recover_interrupted(root, "TEAM-007", "original", "recovery")
            self.assertEqual(
                recover_interrupted(root, "TEAM-007", "original", "recovery", confirmed_stopped=True),
                ("TEAM-007", True),
            )
            self.assertEqual(ledger.read("TEAM-007"), ("recovery", "passed"))
            execute = Mock()
            self.assertEqual(cycle(self.queue, {}, root, "later", execute), (None, False))
            execute.assert_not_called()

    def test_recovery_without_complete_result_marks_failure(self):
        for checkpoint in (None, "{", json.dumps({"tester": self.roles["tester"]})):
            with self.subTest(checkpoint=checkpoint), tempfile.TemporaryDirectory() as root:
                ledger = MissionLedger(Path(root) / "missions.sqlite")
                self.assertTrue(ledger.claim("TEAM-007", "original"))
                if checkpoint is not None:
                    (Path(root) / "TEAM-007.json").write_text(checkpoint, encoding="utf-8")
                self.assertEqual(
                    recover_interrupted(root, "TEAM-007", "original", "recovery", confirmed_stopped=True),
                    ("TEAM-007", False),
                )
                self.assertEqual(ledger.read("TEAM-007"), ("recovery", "failed"))
