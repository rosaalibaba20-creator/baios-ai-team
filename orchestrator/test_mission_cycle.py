import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from mission_cycle import cycle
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
