import unittest
from datetime import datetime, timezone
from scheduler_watchdog import assess, GAP, COOLDOWN

NOW=2000000000
def run(age,event="schedule",status="completed"):
    return {"id":1,"run_attempt":1,"event":event,"status":status,"conclusion":"success",
            "created_at":datetime.fromtimestamp(NOW-age,timezone.utc).isoformat()}
class WatchdogTests(unittest.TestCase):
    def test_native_healthy(self):
        self.assertFalse(assess([run(100)],NOW)["fallback_eligible"])
    def test_native_gap(self):
        self.assertTrue(assess([run(GAP+1)],NOW)["fallback_eligible"])
    def test_active_and_recent_dispatch_suppress_fallback(self):
        for event in (run(100,"workflow_dispatch"),run(GAP+1,"schedule","in_progress")):
            self.assertFalse(assess([run(GAP+2),event],NOW)["fallback_eligible"])
    def test_cooldown(self):
        self.assertFalse(assess([],NOW,NOW-COOLDOWN+1)["fallback_eligible"])
    def test_dispatch_is_not_native_evidence(self):
        evidence=assess([run(100,"workflow_dispatch")],NOW)
        self.assertTrue(evidence["native_stale"])
        self.assertIsNone(evidence["native_run_id"])
