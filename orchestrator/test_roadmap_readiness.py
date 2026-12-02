import unittest
from roadmap_readiness import readiness, readiness_counts

class RoadmapReadinessTests(unittest.TestCase):
    def test_distinguishes_planning_from_execution(self):
        tasks = {"missions": [
            {"id":"done","gate":"engineering","execution":"enabled"},
            {"id":"disabled","gate":"engineering","execution":"not_enabled"},
            {"id":"owner","gate":"owner","execution":"enabled"},
            {"id":"unknown","gate":"engineering","execution":"enabled"},
            {"id":"ready","gate":"engineering","execution":"enabled"},
            {"id":"blocked","gate":"engineering","execution":"enabled"}]}
        records = {"done":{"state":"passed"}, "blocked":{"state":"quarantined"}}
        supported = {"done","ready","blocked"}
        self.assertEqual(readiness(tasks, records, supported),
            {"done":"completed","disabled":"disabled","owner":"external_gate",
             "unknown":"missing_contract","ready":"candidate","blocked":"existing_checkpoint"})
        self.assertEqual(sum(readiness_counts(tasks, records, supported).values()), 6)
    def test_duplicate_rejected(self):
        task = {"id":"duplicate","gate":"engineering","execution":"not_enabled"}
        with self.assertRaises(ValueError):
            readiness({"missions":[task,task]}, {}, set())
