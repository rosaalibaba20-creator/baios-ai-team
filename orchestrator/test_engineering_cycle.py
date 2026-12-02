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
        publisher.prepare_manifest.assert_not_called()
        self.assertEqual(ledger.records[task["id"]]["changes"][TEST], TRUSTED_TEST)
        ledger.records[task["id"]]["changes"][TEST] = "tampered"
        self.assertEqual(advance_engineering(*args), "awaiting_security_review")
        publisher.publish_manifest.assert_not_called()
        publisher.prepare_manifest.assert_not_called()
        ledger.records[task["id"]]["changes"][TEST] = TRUSTED_TEST
        publisher.publish_manifest.return_value = {"head": "head", "branch": "branch", "pr": 1, "url": "url"}
        self.assertEqual(advance_engineering(*args), "awaiting_ci")
        from unittest.mock import call
        expected = ledger.records[task["id"]]["changes"]
        self.assertEqual(publisher.method_calls, [
            call.prepare_manifest(task["id"], "base", expected, {SOURCE, TEST}),
            call.publish_manifest(task["id"], "base", expected, {SOURCE, TEST}),
        ])
        self.assertEqual(generate.call_count, 2)
        publisher.observe_ci.return_value = ("passed", "ci")
        self.assertEqual(advance_engineering(*args), "passed")
        self.assertEqual(ledger.records[task["id"]]["state"], "passed")

    def test_generated_checkpoint_refuses_changed_core_base(self):
        from publication_review import reviewed_manifest
        changes = reviewed_manifest({SOURCE: GOOD, TEST: "placeholder"})
        task = {"id": "club-report-summary", "gate": "engineering", "execution": "enabled",
                "allowed_paths": [SOURCE, TEST], "spec": "synthetic"}
        ledger = Mock()
        ledger.records = {task["id"]: {"state": "generated", "base": "old", "changes": changes}}
        publisher, generate, validate = Mock(), Mock(), Mock()
        self.assertEqual(advance_engineering(task, ledger, publisher, [2,1], None,
                         "new", "image", generate, validate), "head_changed")
        publisher.assert_not_called()
        self.assertEqual(publisher.method_calls, [])
        generate.assert_not_called()
        validate.assert_not_called()
        ledger.save.assert_not_called()

    def test_failed_prepare_does_not_publish_or_regenerate(self):
        from publication_review import reviewed_manifest
        changes = reviewed_manifest({SOURCE: GOOD, TEST: "placeholder"})
        task = {"id": "club-report-summary", "gate": "engineering", "execution": "enabled",
                "allowed_paths": [SOURCE, TEST], "spec": "synthetic"}
        ledger = Mock()
        ledger.records = {task["id"]: {"state": "generated", "base": "base", "changes": changes}}
        publisher, generate, validate = Mock(), Mock(), Mock()
        publisher.prepare_manifest.side_effect = RuntimeError("candidate mismatch")
        with self.assertRaises(RuntimeError):
            advance_engineering(task, ledger, publisher, [2,1], None,
                                "base", "image", generate, validate)
        publisher.publish_manifest.assert_not_called()
        generate.assert_not_called()
        validate.assert_not_called()
        ledger.save.assert_not_called()
