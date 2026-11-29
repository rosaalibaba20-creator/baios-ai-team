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
