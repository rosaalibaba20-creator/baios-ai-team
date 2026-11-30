import unittest
from datetime import datetime, timezone
from acceptance_audit import summarize
START=2000000000
END=START+86400
def event(i,offset,event_type="schedule",attempt=1,sha="head"):
    return {"id":i,"created_at":datetime.fromtimestamp(START+offset,timezone.utc).isoformat(),
            "event":event_type,"run_attempt":attempt,"head_sha":sha,"status":"completed",
            "conclusion":"success","successful_jobs":["verify","cycle"]}
def full():
    return [event(i,i*900) for i in range(96)]
class AcceptanceTests(unittest.TestCase):
    def audit(self,runs,now=END):
        return summarize(runs,START,END,"head",{"verify","cycle"},now)
    def test_complete_native_window(self):
        self.assertTrue(self.audit(full())["native_schedule_pass"])
    def test_long_gap_and_manual_replacement_fail(self):
        runs=[r for i,r in enumerate(full()) if not 10<=i<=14]
        runs.extend(event(i,i*900,"workflow_dispatch") for i in range(10,15))
        self.assertFalse(self.audit(runs)["native_schedule_pass"])
    def test_rerun_wrong_head_and_skipped_cycle_fail(self):
        for change in ({"run_attempt":2},{"head_sha":"other"},{"successful_jobs":["verify"]}):
            runs=full()
            runs[4].update(change)
            self.assertFalse(self.audit(runs)["native_schedule_pass"])
    def test_incomplete_window_fails(self):
        self.assertFalse(self.audit(full(),END-1)["native_schedule_pass"])
