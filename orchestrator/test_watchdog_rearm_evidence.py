import unittest
from watchdog_rearm_evidence import review, TEAM_WORKFLOW

class WatchdogRearmEvidenceTests(unittest.TestCase):
    def evidence(self):
        def run(id, sha, event, result, when):
            return dict(id=id, head_sha=sha, head_branch="main", path=TEAM_WORKFLOW,
                        run_attempt=1, event=event, status="completed",
                        conclusion=result, created_at=when)
        old, recovered, current, head = "a"*40, "b"*40, "c"*40, "d"*40
        state = dict(repo="baios-ai-team", status="dispatch_accepted",
                     last_run_id=None, last_dispatch_at=1767225600)
        reservation = dict(repo=state["repo"], status="dispatch_accepted", dispatch_at=state["last_dispatch_at"],
                           workflow="autonomous-engine.yml",event_type="recovery_request",
                           http=204,created_at=state["last_dispatch_at"]+2)
        failure = run(1,old,"workflow_dispatch","failure","2026-01-01T00:00:02Z")
        recovery = run(2,recovered,"push","success","2026-01-01T01:00:00Z")
        current_run = run(3,current,"push","success","2026-01-01T02:00:00Z")
        good = dict(verify="success",cycle="success")
        ledger = dict(state="passed",owner=[2,1],consumed_authorization="synthetic",
                      recovery_batches=2,prior_quarantine={"state":"quarantined"},pr=4,head=head)
        ci = dict(id=5,head_sha=head,pr=4,status="completed",conclusion="success",event="pull_request",
                  successful_jobs=["Memory tests","PostgreSQL integration tests"],
                  path=".github/workflows/tests.yml",run_attempt=1,created_at="2026-01-01T01:30:00Z")
        approval = dict(repo=state["repo"],dispatch_at=state["last_dispatch_at"],old_sha=old,
                        new_sha=current,failed_run_id=1,recovery_run_id=2,recovery_sha=recovered,
                        core_pr=4,core_head=head,core_ci_run_id=5,current_run_id=3)
        return [state,reservation,failure,dict(verify="success",cycle="failure"),recovery,good.copy(),
                ledger,ci,current,current_run,good.copy(),approval]
    def test_recovered_failure_eligible_only_for_review(self):
        args = self.evidence()
        self.assertEqual(review(*args),"eligible_for_operator_review")
        self.assertEqual(args[0]["status"],"dispatch_accepted")
        self.assertEqual(args[2]["conclusion"],"failure")
    def test_missing_approval(self):
        args = self.evidence()
        args[-1] = None
        self.assertEqual(review(*args),"approval_required")
    def test_changed_head_or_missing_job(self):
        for index,key,value in [(9,"head_sha","e"*40),(10,"cycle","skipped"),
                                (7,"successful_jobs",["Memory tests","Other"]),
                                (6,"owner",[99,1]),(2,"run_attempt",2)]:
            with self.subTest(index=index,key=key):
                args = self.evidence()
                args[index][key] = value
                self.assertEqual(review(*args),"blocked")
    def test_inconsistent_reservation_or_historical_failure(self):
        for index,key,value in [(1,"dispatch_at",0),(2,"conclusion","success"),
                                (6,"prior_quarantine",{}),(7,"head_sha","e"*40)]:
            with self.subTest(index=index,key=key):
                args = self.evidence()
                args[index][key] = value
                self.assertEqual(review(*args),"blocked")

    def test_reject_replayed_or_mismatched_core_ci(self):
        for index,key,value in [(7,"run_attempt",2),(7,"path",".github/workflows/other.yml"),
                                (7,"created_at","2025-12-31T23:00:00Z"),
                                (9,"created_at","2026-01-01T01:10:00Z"),
                                (11,"new_sha","invalid")]:
            with self.subTest(index=index,key=key):
                args = self.evidence()
                args[index][key] = value
                self.assertEqual(review(*args),"blocked")

    def test_reject_invalid_dispatch_receipt(self):
        for key,value in [("http",500),("workflow","other.yml"),("event_type","schedule"),("created_at",0)]:
            with self.subTest(key=key):
                args = self.evidence()
                args[1][key] = value
                self.assertEqual(review(*args),"blocked")
