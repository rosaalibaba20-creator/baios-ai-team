import unittest
from unittest.mock import Mock
from roadmap_executor import execute_roadmap

class RoadmapExecutorTests(unittest.TestCase):
    def test_repair_then_checkpoint(self):
        task = dict(id="x", gate="engineering", execution="enabled", status="planned")
        generate = Mock(side_effect=["bad", "good"])
        validate = Mock(side_effect=[(False, "invalid"), (True, "")])
        checkpoint = Mock(return_value="checkpoint")
        outcome = execute_roadmap(task, {"x": (generate, validate)}, checkpoint, Mock())
        self.assertEqual(outcome.status, "published")
        generate.assert_called_with("invalid")
        checkpoint.assert_called_once_with("x", "good")

    def test_denied_never_generates(self):
        generate = Mock()
        with self.assertRaises(ValueError):
            execute_roadmap(dict(id="x", gate="owner", execution="enabled", status="planned"),
                            {"x": (generate, Mock())}, Mock(), Mock())
        generate.assert_not_called()

    def test_failed_validation_never_checkpoints(self):
        task = dict(id="x", gate="engineering", execution="enabled", status="planned")
        checkpoint = Mock()
        outcome = execute_roadmap(task, {"x": (Mock(), Mock(return_value=(False, "invalid")))},
                                  checkpoint, Mock())
        self.assertEqual(outcome.status, "blocked")
        checkpoint.assert_not_called()
