import unittest
from autonomous_engine import execute_mission

class EngineTests(unittest.TestCase):
    def test_repairs_then_publishes(self):
        generated, published, records = [], [], []
        def generate(feedback):
            generated.append(feedback)
            return len(generated)
        result = execute_mission(generate, lambda c: (c == 2, "test failure"),
                                 lambda c: published.append(c) or "PR", records.append)
        self.assertEqual(generated, ["", "test failure"])
        self.assertEqual(published, [2])
        self.assertEqual(result.attempts, 2)
        self.assertEqual(records, [result])

    def test_exhausted_never_publishes(self):
        records = []
        result = execute_mission(lambda _: 0, lambda _: (False, "failed"),
                                 lambda _: self.fail("unsafe publication"), records.append)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.attempts, 3)
        self.assertEqual(records, [result])

if __name__ == "__main__":
    unittest.main()
