import unittest
from unittest.mock import Mock
from recovery_authorization import AUTHORIZATION, CORE_BASE, EXPECTED
from roadmap_queue import select_roadmap
from engineering_cycle import advance_engineering
from publication_review import SOURCE, TEST, TRUSTED_TEST

class Ledger:
    def __init__(self):
        self.records = {"club-report-summary": EXPECTED.copy()}
    def save(self, mission, record):
        self.records[mission] = record

class AuthorizedRecoveryTests(unittest.TestCase):
    def task(self):
        return {"id": "club-report-summary", "gate": "engineering", "status": "planned",
                "execution": "enabled", "spec": "Synthetic", "allowed_paths": [SOURCE, TEST],
                "recovery_authorization": AUTHORIZATION}

    def test_disabled_without_opt_in(self):
        task = self.task()
        del task["recovery_authorization"]
        ledger = Ledger()
        provider = Mock()
        self.assertIsNone(select_roadmap({"missions": [task]}, ledger.records, {task["id"]}))
        self.assertEqual(advance_engineering(task, ledger, None, [1,1], None,
                        CORE_BASE, "image", provider), "quarantined")
        provider.assert_not_called()

    def test_authorized_failure_consumes_once_and_preserves_history(self):
        task = self.task()
        ledger = Ledger()
        provider = Mock(side_effect=ValueError("invalid"))
        self.assertEqual(select_roadmap({"missions": [task]}, ledger.records, {task["id"]}), task)
        self.assertEqual(advance_engineering(task, ledger, None, [1,1], None,
                         CORE_BASE, "image", provider), "quarantined")
        rec = ledger.records[task["id"]]
        self.assertEqual(rec["prior_quarantine"], EXPECTED)
        self.assertEqual(rec["recovery_batches"], 2)
        self.assertEqual(rec["consumed_authorization"], AUTHORIZATION)
        self.assertEqual(rec["attempt"], 1)
        self.assertIsNone(select_roadmap({"missions": [task]}, ledger.records, {task["id"]}))
        self.assertEqual(advance_engineering(task, ledger, None, [2,1], None,
                         CORE_BASE, "image", provider), "quarantined")
        provider.assert_called_once()

    def test_wrong_base_or_record_denies_recovery(self):
        for base, altered in (("wrong", False), (CORE_BASE, True)):
            ledger = Ledger()
            if altered:
                ledger.records["club-report-summary"]["attempt"] = 1
            provider = Mock()
            self.assertEqual(advance_engineering(self.task(), ledger, None, [1,1],
                             None, base, "image", provider), "quarantined")
            provider.assert_not_called()
