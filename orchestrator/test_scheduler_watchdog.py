import unittest
import contextlib
import io
import json
import tempfile
from unittest.mock import patch
from datetime import datetime, timezone
from scheduler_watchdog import assess, main, GAP, COOLDOWN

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

    def test_health_classification(self):
        self.assertEqual(assess([run(100)],NOW)["health"],"healthy")
        self.assertEqual(assess([run(GAP+1)],NOW)["health"],"stale")
        self.assertEqual(assess([run(100,status="in_progress")],NOW)["health"],"pending")
        self.assertEqual(assess([dict(run(100),conclusion="failure")],NOW)["health"],"failed")
        self.assertEqual(assess([dict(run(100),run_attempt=2)],NOW)["health"],"rerun_requires_audit")

    def test_unknown_and_stale_fail_service_without_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.argv",["watchdog","--state",tmp+"/state.json"]), patch("scheduler_watchdog.time.time",return_value=NOW), patch("scheduler_watchdog.request",side_effect=[OSError("private"),{"workflow_runs":[run(GAP+1)]}]) as request:
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(main(),2)
            results=[json.loads(line) for line in stream.getvalue().splitlines()]
            self.assertEqual([r["health"] for r in results],["unknown","stale"])
            self.assertEqual(request.call_count,2)
            self.assertNotIn("private",stream.getvalue())

    def test_healthy_service_exits_success(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.argv",["watchdog","--state",tmp+"/state.json"]), patch("scheduler_watchdog.time.time",return_value=NOW), patch("scheduler_watchdog.request",return_value={"workflow_runs":[run(100)]}):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(),0)
