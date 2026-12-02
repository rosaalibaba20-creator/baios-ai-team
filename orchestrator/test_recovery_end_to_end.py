"""Offline end-to-end recovery rehearsal with actual manifest policy."""
import json
import unittest
from unittest.mock import Mock
from engineering_cycle import advance_engineering
from engineering_generator import generate_patch
from publication_review import SOURCE, TEST, TRUSTED_TEST
from roadmap_queue import select_roadmap

class Ledger:
    def __init__(self):
        self.records = {"club-report-summary": {"state": "validation_failed",
            "owner": [46766338885, 1], "base": "synthetic-base"}}
    def save(self, mission, record):
        self.records[mission] = record

class RecoveryEndToEnd(unittest.TestCase):
    def test_recovery_from_legacy_failure_to_validated_checkpoint(self):
        task = {"id": "club-report-summary", "gate": "engineering", "execution": "enabled",
                "status": "planned", "spec": "Synthetic counts", "allowed_paths": [SOURCE, TEST]}
        ledger = Ledger()
        source = """def summarize_counts(new_members, returning_members):
    if type(new_members) is not int or type(returning_members) is not int:
        raise ValueError("Invalid counts")
    if new_members < 0 or returning_members < 0:
        raise ValueError("Invalid counts")
    return {"new_members": new_members, "returning_members": returning_members}
"""
        raw = "```json\n" + json.dumps({SOURCE: source, TEST: "pass"}) + "\n```"
        provider = Mock(return_value=raw)
        calls = []
        def generate(spec, paths, call_id):
            calls.append(call_id)
            return generate_patch(spec, paths, call_id, provider)
        def validate(core, changes, paths, image):
            self.assertEqual(set(changes), set(paths))
            self.assertEqual(changes[TEST], TRUSTED_TEST)
            # Candidate behavior is checked by trusted CI Docker harness separately.
            return True, ""
        publisher = Mock()
        publisher.publish_manifest.return_value = None
        selected = select_roadmap({"missions": [task]}, ledger.records, {task["id"]})
        self.assertEqual(advance_engineering(selected, ledger, publisher, [1, 1],
            None, "synthetic-base", "synthetic-image", generate, validate), "awaiting_core_branch")
        self.assertEqual(ledger.records[task["id"]]["state"], "generated")
        self.assertEqual(ledger.records[task["id"]]["recovery_batches"], 1)
        self.assertEqual(calls, ["club-report-summary-recovery-1-1"])
        publisher.publish_manifest.assert_not_called()
        self.assertEqual(advance_engineering(task, ledger, publisher, [2, 1],
            None, "synthetic-base", "synthetic-image", generate, validate), "awaiting_core_branch")
        provider.assert_called_once()
        publisher.publish_manifest.assert_called_once()
