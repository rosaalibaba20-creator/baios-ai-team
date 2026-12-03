"""Keep push verification separate from live and native execution."""
from pathlib import Path
import unittest

class WorkflowTriggerCoverage(unittest.TestCase):
    def test_main_push_covers_orchestrator(self):
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github/workflows/autonomous-engine.yml").read_text(encoding="utf-8")
        push = workflow.split("\n  push:\n", 1)[1].split("\n  schedule:", 1)[0]
        self.assertIn("branches: [main]", push)
        self.assertIn("- 'orchestrator/**'", push)
        self.assertIn("- 'state/product-roadmap-backlog.json'", push)
        self.assertIn("- '.github/workflows/autonomous-engine.yml'", push)

    def test_preserves_execution_gates(self):
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github/workflows/autonomous-engine.yml").read_text(encoding="utf-8")
        cycle = workflow.split("\n  cycle:\n", 1)[1]
        self.assertIn("github.ref == 'refs/heads/main' && "
                      "(github.event_name == 'schedule' || github.event_name == 'workflow_dispatch')", cycle)
        self.assertNotIn("github.event_name == 'push'", cycle)
        self.assertEqual(workflow.count("- cron:"), 1)
        self.assertIn("- cron: '07,22,37,52 * * * *'", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        self.assertIn("needs: verify", workflow)
        self.assertIn("environment: baios-core-pr", workflow)
