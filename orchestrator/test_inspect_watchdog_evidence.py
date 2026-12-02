import json
import unittest
from pathlib import Path
from inspect_watchdog_evidence import inspect_snapshot

class HistoricalWatchdogEvidenceTests(unittest.TestCase):
    def test_recorded_candidate_is_consistent_but_not_authorized(self):
        path = Path(__file__).resolve().parents[1] / "docs/evidence/watchdog-recovery-46766338885.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertIsNone(data["approval"])
        result = inspect_snapshot(data)
        self.assertTrue(result["candidate_consistent"])
        self.assertEqual(result["authorization"], "not_granted")
        self.assertFalse(result["production_mutation"])
        self.assertFalse(result["native_schedule_pass"])
    def test_missing_evidence_fails_closed(self):
        self.assertFalse(inspect_snapshot({})["candidate_consistent"])
