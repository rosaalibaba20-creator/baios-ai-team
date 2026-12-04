import copy
import unittest
from roadmap_acceptance import accept_reviewed_mission

HEAD = "a" * 40
MERGE = "b" * 40
MAIN = "c" * 40
REPO = "rosaalibaba20-creator/baios-core"
MISSION = "IN33-01"


class Ledger:
    def __init__(self):
        self.records = {MISSION: {"state": "passed", "pr": 155, "head": HEAD, "branch": "candidate"}}
        self.writes = 0

    def save(self, mission, record):
        self.writes += 1
        self.records[mission] = record


class Publisher:
    repository = REPO

    def __init__(self):
        self.api = self
        self.pull = {"number": 155, "head": {"sha": HEAD, "ref": "candidate"},
                     "base": {"ref": "main", "repo": {"full_name": REPO}},
                     "merged": True, "state": "closed", "merge_commit_sha": MERGE,
                     "user": {"id": 1}}
        self.reviews = [{"id": 10, "user": {"id": 2}, "state": "APPROVED", "commit_id": HEAD}]
        self.ci = ("passed", "https://github.com/rosaalibaba20-creator/baios-core/actions/runs/1")
        self.compare = {"status": "ahead", "merge_base_commit": {"sha": MERGE}}

    def request(self, path):
        responses = {"pulls/155": self.pull, "pulls/155/reviews?per_page=100": self.reviews,
                     "git/ref/heads/main": {"object": {"sha": MAIN}},
                     f"compare/{MERGE}...{MAIN}": self.compare}
        return copy.deepcopy(responses[path])

    def observe_ci(self, record):
        return self.ci


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.ledger = Ledger()
        self.publisher = Publisher()

    def run_acceptance(self, **overrides):
        args = {"expected_pr": 155, "expected_head": HEAD, "reviewer_ids": {2}, **overrides}
        return accept_reviewed_mission(MISSION, self.ledger, self.publisher, **args)

    def reject(self, reason, **overrides):
        original = copy.deepcopy(self.ledger.records)
        self.assertEqual(self.run_acceptance(**overrides), reason)
        self.assertEqual(self.ledger.records, original)
        self.assertEqual(self.ledger.writes, 0)

    def test_accepted_receipt_and_idempotence(self):
        self.assertEqual(self.run_acceptance(), "accepted")
        self.assertEqual(self.ledger.records[MISSION]["acceptance"]["head"], HEAD)
        self.assertEqual(self.ledger.records[MISSION]["acceptance"]["merge"], MERGE)
        self.assertEqual(self.ledger.records[MISSION]["acceptance"]["reviewer_ids"], [2])
        self.assertEqual(self.run_acceptance(), "already_accepted")
        self.assertEqual(self.ledger.writes, 1)

    def test_ci_alone_does_not_accept(self):
        self.publisher.pull["merged"] = False
        self.reject("awaiting_merge")

    def test_pin_and_target(self):
        self.reject("candidate_changed", expected_head="d" * 40)
        self.publisher.pull["base"]["ref"] = "other"
        self.reject("candidate_changed")

    def test_author_and_untrusted_reviewer(self):
        self.reject("awaiting_independent_review", reviewer_ids={3})
        self.publisher.pull["user"]["id"] = 2
        self.reject("awaiting_independent_review")

    def test_stale_approval(self):
        self.publisher.reviews[0]["commit_id"] = "d" * 40
        self.reject("awaiting_independent_review")

    def test_changes_requested(self):
        self.publisher.reviews.append({"id": 11, "user": {"id": 3}, "state": "CHANGES_REQUESTED"})
        self.reject("changes_requested")

    def test_dismissed_approval(self):
        self.publisher.reviews.append({"id": 11, "user": {"id": 2}, "state": "DISMISSED"})
        self.reject("awaiting_independent_review")

    def test_ci_failure(self):
        self.publisher.ci = ("ci_failed", None)
        self.reject("awaiting_verified_ci")

    def test_merge_not_reachable(self):
        self.publisher.compare["merge_base_commit"]["sha"] = HEAD
        self.reject("merge_not_on_main")

    def test_authorization_required(self):
        self.reject("missing_authorization", reviewer_ids=set())

    def test_incomplete_review_page(self):
        self.publisher.reviews *= 100
        self.reject("incomplete_reviews")

    def test_no_passed_checkpoint(self):
        self.ledger.records[MISSION]["state"] = "awaiting_ci"
        self.reject("awaiting_ci")

    def test_invalid_existing_accepted_state_is_not_idempotent_success(self):
        self.ledger.records[MISSION]["state"] = "accepted"
        self.reject("invalid_acceptance_receipt")

    def test_noncanonical_ci_receipt_does_not_write(self):
        self.publisher.ci = ("passed", "https://example.com/1")
        self.reject("invalid_acceptance_receipt")
