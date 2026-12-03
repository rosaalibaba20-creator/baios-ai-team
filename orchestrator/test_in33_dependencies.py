import unittest
from roadmap_queue import select_roadmap
from roadmap_readiness import readiness


def task(id, dependencies=None, **overrides):
    result = {"id": id, "gate": "engineering", "status": "planned", "execution": "enabled"}
    if dependencies is not None:
        result["depends_on"] = dependencies
    return {**result, **overrides}


def accepted(mission):
    return {"state": "accepted", "pr": 155, "head": "a" * 40,
            "acceptance": {"version": 1, "mission": mission,
                "repository": "rosaalibaba20-creator/baios-core", "pr": 155,
                "head": "a" * 40, "merge": "b" * 40, "observed_main": "c" * 40,
                "reviewer_ids": [2],
                "ci": "https://github.com/rosaalibaba20-creator/baios-core/actions/runs/1"}}


class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.backlog = {"missions": [task("IN33-01"), task("IN33-02", ["IN33-01"]), task("IN33-03", ["IN33-02"])]}
        self.handlers = {"IN33-01", "IN33-02", "IN33-03"}

    def test_initial_stage_only(self):
        self.assertEqual(select_roadmap(self.backlog, {}, self.handlers)["id"], "IN33-01")

    def test_ci_pass_is_not_acceptance(self):
        for state in ("passed", "awaiting_ci", "quarantined", "interrupted", "offline_passed"):
            with self.subTest(state=state):
                records = {"IN33-01": {"state": state}}
                self.assertIsNone(select_roadmap(self.backlog, records, {"IN33-02", "IN33-03"}))
                self.assertEqual(readiness(self.backlog, records, self.handlers)["IN33-02"], "waiting_for_predecessor")

    def test_accepted_predecessor_unlocks_only_next(self):
        records = {"IN33-01": accepted("IN33-01")}
        self.assertEqual(select_roadmap(self.backlog, records, self.handlers)["id"], "IN33-02")
        self.assertEqual(readiness(self.backlog, records, self.handlers)["IN33-02"], "candidate")
        self.assertEqual(readiness(self.backlog, records, self.handlers)["IN33-03"], "waiting_for_predecessor")

    def test_resume_cannot_bypass_dependency(self):
        records = {"IN33-01": {"state": "passed"}, "IN33-02": {"state": "generated"}}
        self.assertIsNone(select_roadmap(self.backlog, records, self.handlers))
        records["IN33-01"] = accepted("IN33-01")
        self.assertEqual(select_roadmap(self.backlog, records, self.handlers)["id"], "IN33-02")

    def test_invalid_dependencies_fail_closed(self):
        for deps in (["missing"], ["IN33-02"], ["IN33-03"], ["IN33-01", "IN33-01"], "IN33-01", [None], [ [] ]):
            with self.subTest(deps=deps):
                backlog = {"missions": [task("IN33-01"), task("IN33-02", deps), task("IN33-03")]}
                with self.assertRaises(ValueError):
                    select_roadmap(backlog, {}, self.handlers)
                with self.assertRaises(ValueError):
                    readiness(backlog, {}, self.handlers)

    def test_existing_gates_are_preserved(self):
        for overrides in ({"execution": "not_enabled"}, {"gate": "owner"}, {"gate": "staging"}, {"gate": "post_mvp"}):
            backlog = {"missions": [task("IN33-01"), task("IN33-02", ["IN33-01"], **overrides)]}
            self.assertIsNone(select_roadmap(backlog, {"IN33-01": accepted("IN33-01")}, self.handlers))
        self.assertIsNone(select_roadmap(self.backlog, {"IN33-01": accepted("IN33-01")}, set()))

    def test_multiple_dependencies_require_all(self):
        backlog = {"missions": [task("a"), task("b"), task("c", ["a", "b"])]}
        records = {"a": accepted("a"), "b": {"state": "passed"}}
        self.assertIsNone(select_roadmap(backlog, records, {"c"}))
        records["b"] = accepted("b")
        self.assertEqual(select_roadmap(backlog, records, {"c"})["id"], "c")

    def test_naked_accepted_and_wrong_mission_receipts_block(self):
        for record in ({"state": "accepted"}, accepted("other")):
            with self.subTest(record=record):
                records = {"IN33-01": record}
                self.assertIsNone(select_roadmap(self.backlog, records, self.handlers))
                self.assertEqual(readiness(self.backlog, records, self.handlers)["IN33-01"],
                                 "invalid_acceptance_receipt")
                self.assertEqual(readiness(self.backlog, records, self.handlers)["IN33-02"],
                                 "waiting_for_predecessor")

    def test_inconsistent_receipts_block(self):
        for key, value in (("head", "d" * 40), ("pr", True), ("reviewer_ids", []),
                           ("repository", "other/repo"), ("ci", "https://example.com")):
            with self.subTest(key=key):
                record = accepted("IN33-01")
                record["acceptance"][key] = value
                self.assertIsNone(select_roadmap(self.backlog, {"IN33-01": record}, self.handlers))
