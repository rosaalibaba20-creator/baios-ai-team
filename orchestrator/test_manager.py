import unittest
from manager import select

class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.b = {"mode":"manual","scheduled_runs_enabled":False}
    def test_select(self):
        self.assertEqual(select({"tasks":[{"id":"A","status":"completed"},{"id":"B","status":"pending","depends_on":["A"]}]},self.b),"B")
    def test_blocked_dependency(self):
        self.assertIsNone(select({"tasks":[{"id":"A","status":"blocked"},{"id":"B","status":"pending","depends_on":["A"]}]},self.b))
    def test_missing_dependency(self):
        self.assertIsNone(select({"tasks":[{"id":"B","status":"pending","depends_on":["A"]}]},self.b))
    def test_sensitive_tasks(self):
        self.assertIsNone(select({"tasks":[{"id":"TEAM-005","status":"pending"},{"id":"TEAM-006","status":"pending"}]},self.b))
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            select({"tasks":[{"id":"A"},{"id":"A"}]},self.b)
    def test_schedule(self):
        with self.assertRaises(ValueError):
            select({"tasks":[]},{"mode":"manual","scheduled_runs_enabled":True})
