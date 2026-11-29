import unittest
from unittest.mock import Mock
from engineering_cycle import advance_engineering
from publication_review import SOURCE, TEST, TRUSTED_TEST
from test_publication_review import GOOD

class EngineeringCycleTests(unittest.TestCase):
    def test_retry_checkpoint_publish_and_ci(self):
        ledger = Mock()
        ledger.records = {}
        ledger.save.side_effect = lambda key, value: ledger.records.update({key: value})
        publisher = Mock()
        task = {"id": "club-report-summary", "gate": "engineering", "execution": "enabled",
                "allowed_paths": [SOURCE, TEST], "spec": "synthetic"}
        changes = {SOURCE: GOOD, TEST: "untrusted test"}
        generate = Mock(return_value=changes)
        validate = Mock(side_effect=[(False, ""), (True, "")])
        args = (task, ledger, publisher, [1, 1], None, "base", "image", generate, validate)
        self.assertEqual(advance_engineering(*args), "awaiting_core_branch")
        self.assertEqual(generate.call_count, 2)
        publisher.publish_manifest.assert_not_called()
        self.assertEqual(ledger.records[task["id"]]["changes"][TEST], TRUSTED_TEST)
        ledger.records[task["id"]]["changes"][TEST] = "tampered"
        self.assertEqual(advance_engineering(*args), "awaiting_security_review")
        publisher.publish_manifest.assert_not_called()
        ledger.records[task["id"]]["changes"][TEST] = TRUSTED_TEST
        publisher.publish_manifest.return_value = {"head": "head", "branch": "branch", "pr": 1, "url": "url"}
        self.assertEqual(advance_engineering(*args), "awaiting_ci")
        publisher.observe_ci.return_value = ("passed", "ci")
        self.assertEqual(advance_engineering(*args), "passed")
        self.assertEqual(ledger.records[task["id"]]["state"], "passed")
