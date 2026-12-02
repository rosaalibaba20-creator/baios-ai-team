import unittest
from unittest.mock import Mock
from offline_consent_rehearsal import rehearse_consent, MISSION

class OfflineConsentRehearsalTests(unittest.TestCase):
    def test_waits_for_predecessor(self):
        validator = Mock()
        result, status = rehearse_consent(None, None, {}, validator)
        self.assertEqual(status, "waiting_for_predecessor")
        self.assertEqual(result, {})
        validator.assert_not_called()

    def test_pass_records_only_synthetic_state_and_no_replay(self):
        original = {"club-report-summary": {"state": "passed"}}
        validator = Mock(return_value=(True, ""))
        result, status = rehearse_consent(None, None, original, validator)
        self.assertEqual(status, "offline_passed")
        self.assertNotIn(MISSION, original)
        self.assertEqual(result[MISSION]["mode"], "synthetic_rehearsal")
        self.assertEqual(rehearse_consent(None, None, result, validator)[1], "already_recorded")
        validator.assert_called_once()

    def test_failed_acceptance_never_marked_passed(self):
        original = {"club-report-summary": {"state": "passed"}}
        validator = Mock(return_value=(False, "synthetic failure"))
        result, status = rehearse_consent(None, None, original, validator)
        self.assertEqual(status, "offline_failed")
        self.assertEqual(result[MISSION]["state"], "offline_failed")
        self.assertEqual(rehearse_consent(None, None, result, validator)[1], "already_recorded")
        validator.assert_called_once()
