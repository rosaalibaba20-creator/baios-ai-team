import json
import unittest
from unittest.mock import Mock
from consent_live_probe import advance_consent_probe, MISSION, CORE_BASE, AUTHORIZATION

class Ledger:
    def __init__(self):
        self.records = {"club-report-summary": {"state": "passed"}}
    def save(self, mission, record):
        self.records[mission] = record.copy()

class ConsentLiveProbeTests(unittest.TestCase):
    def setUp(self):
        self.ledger = Ledger()
        self.validate = Mock(return_value=(True, ""))
        self.provider = Mock(return_value=json.dumps(["reject"] * 8))
    def run_probe(self, base=CORE_BASE):
        return advance_consent_probe(self.ledger, [1, 1], None, base, "image",
                                     self.provider, self.validate)
    def test_checkpoint_before_call_and_no_replay(self):
        def answer(*args, **kwargs):
            self.assertEqual(self.ledger.records[MISSION]["state"], "generating")
            self.assertEqual(self.ledger.records[MISSION]["consumed_authorization"], AUTHORIZATION)
            return json.dumps(["reject"] * 8)
        self.provider.side_effect = answer
        self.assertEqual(self.run_probe(), "passed")
        self.assertEqual(self.run_probe(), "already_recorded")
        self.provider.assert_called_once()
        self.validate.assert_called_once()
    def test_wrong_base_and_missing_predecessor(self):
        self.assertEqual(self.run_probe("wrong"), "head_changed")
        self.ledger.records.clear()
        self.assertEqual(self.run_probe(), "waiting_for_predecessor")
        self.provider.assert_not_called()
        self.validate.assert_not_called()
    def test_preflight_failure(self):
        self.validate.return_value = (False, "failure")
        self.assertEqual(self.run_probe(), "preflight_failed")
        self.assertNotIn(MISSION, self.ledger.records)
        self.provider.assert_not_called()
    def test_ambiguous_provider_failure_no_replay(self):
        self.provider.side_effect = TimeoutError()
        self.assertEqual(self.run_probe(), "interrupted")
        self.assertEqual(self.run_probe(), "already_recorded")
        self.provider.assert_called_once()
    def test_bad_response_quarantined(self):
        self.provider.return_value = '["accept"]'
        self.assertEqual(self.run_probe(), "quarantined")
        self.assertEqual(self.run_probe(), "already_recorded")
        self.provider.assert_called_once()
    def test_durable_save_failure_blocks_call(self):
        self.ledger.save = Mock(side_effect=RuntimeError("CAS conflict"))
        with self.assertRaises(RuntimeError):
            self.run_probe()
        self.provider.assert_not_called()
    def test_existing_generating_checkpoint_never_replays(self):
        self.ledger.records[MISSION] = {"state": "generating"}
        self.assertEqual(self.run_probe(), "already_recorded")
        self.provider.assert_not_called()
