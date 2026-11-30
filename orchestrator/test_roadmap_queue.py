import unittest
from roadmap_queue import select_roadmap

class RoadmapQueueTests(unittest.TestCase):
    def test_only_enabled_engineering_handler_is_selected(self):
        tasks = [{"id": k, "gate": gate, "status": "planned", "execution": "enabled"}
                 for k, gate in [("a", "owner"), ("b", "engineering"), ("c", "engineering")]]
        self.assertEqual(select_roadmap({"missions": tasks}, {}, {"c"})["id"], "c")
        self.assertIsNone(select_roadmap({"missions": tasks}, {"c": {"state": "passed"}}, {"c"}))
        self.assertIsNone(select_roadmap({"missions": tasks}, {}, {"a"}))
        tasks[2]["execution"] = "not_enabled"
        self.assertIsNone(select_roadmap({"missions": tasks}, {}, {"c"}))

    def test_duplicate_ids_are_rejected(self):
        task = {"id": "a", "gate": "engineering"}
        with self.assertRaises(ValueError):
            select_roadmap({"missions": [task, task]}, {}, set())

    def test_resumable_has_priority_and_terminal_not_replayed(self):
        tasks = [{"id": k, "gate": "engineering", "status": "planned", "execution": "enabled"}
                 for k in ("fresh", "pending", "terminal", "unsupported")]
        records = {"pending": {"state": "awaiting_ci"}, "terminal": {"state": "passed"}}
        self.assertEqual(select_roadmap({"missions": tasks}, records, {"fresh", "pending", "terminal"})["id"], "pending")
        records["pending"]["state"] = "head_changed"
        self.assertEqual(select_roadmap({"missions": tasks}, records, {"fresh", "pending", "terminal"})["id"], "fresh")
        records["fresh"] = {"state": "interrupted"}
        self.assertIsNone(select_roadmap({"missions": tasks}, records, {"fresh", "pending", "terminal"}))
