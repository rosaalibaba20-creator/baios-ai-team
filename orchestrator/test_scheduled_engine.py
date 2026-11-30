import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from unittest.mock import patch

from core_relay import relay
from github_missions import CorePublisher, GitHubLedger
from scheduled_engine import advance, generated_cases, parse_queue, reconcile_ci, render, validate


TASK = {"id": "CORE-CLUB-BOUNDARY-001", "profile": "outer_whitespace", "after": None}
SECOND = {"id": "CORE-CLUB-BOUNDARY-002", "profile": "unsupported_unicode", "after": TASK["id"]}
PROPOSAL = {"head": "head", "branch": "agent/auto-example", "pr": 108, "url": "url"}


class MemoryLedger:
    def __init__(self):
        self.records = {}
        self.previous_finished = Mock(return_value=True)

    def save(self, mission, record):
        self.records[mission] = record


class ScheduledEngineTests(unittest.TestCase):
    def setUp(self):
        self.ledger = MemoryLedger()
        self.publisher = Mock()
        self.publisher.publish.return_value = PROPOSAL
        self.generator = Mock(return_value=["\t09000000071", "09000\t000071"])
        self.verifier = Mock(return_value=(True, ""))
        self.owner = [123, 1]

    def cycle(self, base="base"):
        return advance(
            [TASK, SECOND], self.ledger, self.publisher, self.owner, Path("."), base,
            self.generator, self.verifier,
        )

    def test_duplicate_regression_profile_is_rejected(self):
        duplicate = {"id": "CORE-CLUB-DUPLICATE", "profile": TASK["profile"], "after": None}
        with self.assertRaises(ValueError):
            parse_queue([TASK, duplicate])

    def test_four_roles_supply_data_only(self):
        def provider(prompt, **kwargs):
            self.assertIn("data only", prompt)
            return json.dumps(["\t09000000071", "09000\t000071", "print('invalid')"])

        fake = Mock(side_effect=provider)
        cases = generated_cases(TASK, "", fake)
        self.assertEqual(fake.call_count, 4)
        self.assertEqual(len({item.kwargs["call_id"] for item in fake.call_args_list}), 4)
        self.assertIn("\t09000000071", cases)
        self.assertNotIn("print", render(cases))

    def test_real_candidate_test_runs_against_checked_out_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            core = Path(directory)
            membership = core / "src/domains/customer_club/membership.py"
            membership.parent.mkdir(parents=True)
            membership.write_text(
                "def normalize_mobile(value):\n"
                "    value = value.strip()\n"
                "    if len(value) != 11 or not value.isascii() or not value.isdecimal():\n"
                "        raise ValueError('invalid')\n"
                "    return '+98' + value[1:]\n"
            )
            cases = ["\t09000000071", "09000\t000071", "\n09000000072",
                     "090000 00072", " 09000000073 "]
            self.assertTrue(validate(cases, TASK["profile"], core)[0])
            membership.write_text("def normalize_mobile(value):\n    return value\n")
            self.assertFalse(validate(cases, TASK["profile"], core)[0])

    def test_resume_after_publication_failure_without_repeat_generation(self):
        self.publisher.publish.side_effect = [RuntimeError("temporary outage"), PROPOSAL]
        with self.assertRaisesRegex(RuntimeError, "outage"):
            self.cycle()
        self.assertEqual(self.ledger.records[TASK["id"]]["state"], "generated")
        self.assertEqual(self.cycle("new-main"), (TASK["id"], "awaiting_ci", "url"))
        self.generator.assert_called_once()
        self.assertEqual(self.publisher.publish.call_args.args[1], "base")
        self.publisher.observe_ci.return_value = ("passed", "ci")
        self.publisher.publish.side_effect = None
        self.assertEqual(self.cycle(), (SECOND["id"], "awaiting_ci", "url"))
        self.assertEqual(self.ledger.records[TASK["id"]]["state"], "passed")

    def test_interrupted_owner_is_not_reissued(self):
        self.ledger.records[TASK["id"]] = {"state": "generating", "owner": [121, 1]}
        self.ledger.previous_finished.return_value = False
        self.assertEqual(self.cycle()[1], "busy")
        self.ledger.previous_finished.return_value = True
        self.assertEqual(self.cycle()[1], "interrupted")
        self.assertEqual(self.cycle()[1], "idle")
        self.generator.assert_not_called()

    def test_invalid_output_retries_then_blocks_successor(self):
        self.verifier.return_value = False, "invalid"
        self.assertEqual(self.cycle()[1], "validation_failed")
        self.assertEqual(self.generator.call_count, 2)
        self.assertEqual(self.cycle()[1], "idle")
        self.publisher.publish.assert_not_called()

    def test_waits_for_native_core_branch_without_new_generation(self):
        self.publisher.publish.return_value = None
        self.assertEqual(self.cycle()[1], "awaiting_core_branch")
        self.assertEqual(self.cycle()[1], "awaiting_core_branch")
        self.generator.assert_called_once()

    def test_relay_revalidates_against_the_saved_base(self):
        base = "a" * 40
        cases = [" 09000000071 "]
        self.ledger.records[TASK["id"]] = {"state": "generated", "base": base, "cases": cases}
        self.publisher.prepare.return_value = "branch-head"
        with patch("core_relay.subprocess.run") as git, patch("core_relay.validate", return_value=(True, "")) as verify:
            self.assertEqual(relay([TASK], self.ledger, self.publisher, Path(".")), (TASK["id"], "branch-head"))
        self.assertEqual(git.call_args_list[0].args[0], ["git", "merge-base", "--is-ancestor", base, "refs/remotes/origin/main"])
        verify.assert_called_once_with(cases, TASK["profile"], Path("."))
        self.publisher.prepare.assert_called_once()


class CIReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.ledger = MemoryLedger()
        self.mission = TASK["id"]
        self.ledger.records[self.mission] = {
            **PROPOSAL, "state": "awaiting_ci", "owner": [123, 1],
        }
        self.publisher = Mock()
        self.sleep = Mock()

    def test_pending_then_success_is_saved_in_same_cycle(self):
        self.publisher.observe_ci.side_effect = [
            ("awaiting_ci", None), ("awaiting_ci", "ci"), ("passed", "ci"),
        ]
        result = reconcile_ci(self.mission, self.ledger, self.publisher,
                              attempts=3, interval=15, sleep=self.sleep)
        self.assertEqual(result, (self.mission, "passed", "ci"))
        self.assertEqual(self.ledger.records[self.mission]["state"], "passed")
        self.assertEqual(self.ledger.records[self.mission]["owner"], [123, 1])
        self.assertEqual(self.sleep.call_count, 2)
        self.publisher.publish.assert_not_called()

    def test_timeout_is_bounded_and_remains_resumable(self):
        self.publisher.observe_ci.return_value = ("awaiting_ci", "ci")
        result = reconcile_ci(self.mission, self.ledger, self.publisher,
                              attempts=3, sleep=self.sleep)
        self.assertEqual(result, (self.mission, "awaiting_ci", "ci"))
        self.assertEqual(self.publisher.observe_ci.call_count, 3)
        self.assertEqual(self.sleep.call_count, 2)
        self.assertEqual(self.ledger.records[self.mission]["state"], "awaiting_ci")

    def test_failed_or_changed_head_cannot_pass(self):
        for status in ("ci_failed", "head_changed", "closed"):
            with self.subTest(status=status):
                self.ledger.records[self.mission]["state"] = "awaiting_ci"
                self.publisher.observe_ci.return_value = (status, None)
                result = reconcile_ci(self.mission, self.ledger, self.publisher,
                                      attempts=3, sleep=self.sleep)
                self.assertEqual(result[1], status)
                self.assertEqual(self.ledger.records[self.mission]["state"], status)
        self.sleep.assert_not_called()
        self.publisher.publish.assert_not_called()

    def test_no_poll_for_already_completed_mission(self):
        self.ledger.records[self.mission]["state"] = "passed"
        with self.assertRaises(ValueError):
            reconcile_ci(self.mission, self.ledger, self.publisher, sleep=self.sleep)
        self.publisher.observe_ci.assert_not_called()


class GitHubMissionsTests(unittest.TestCase):
    def test_ledger_passes_blob_sha_to_optimistic_write(self):
        api = Mock()
        api.request.side_effect = [
            {"object": {"sha": "ref"}},
            {"sha": "old-blob", "content": "e30="},
            {"content": {"sha": "new-blob"}},
        ]
        ledger = GitHubLedger(api, "workflow")
        ledger.load()
        ledger.save("m", {"state": "generating"})
        self.assertEqual(api.request.call_args.kwargs["data"]["sha"], "old-blob")
        self.assertEqual(ledger.blob_sha, "new-blob")

    def test_publisher_reuses_exact_branch_and_pull_after_restart(self):
        api = Mock(repository="owner/core")
        api.request.side_effect = [
            {"object": {"sha": "head"}},
            [{"head": {"sha": "head"}, "number": 108, "html_url": "url"}],
        ]
        publisher = CorePublisher(api)
        publisher.verify_candidate = Mock()
        result = publisher.publish("MISSION", "base", "test.py", "fixture")
        publisher.verify_candidate.assert_called_once_with("head", "base", "test.py", "fixture")
        self.assertEqual(result["pr"], 108)
        self.assertTrue(all("method" not in call.kwargs for call in api.request.call_args_list))

    def test_ci_requires_both_jobs_and_exact_candidate(self):
        run = {
            "path": CorePublisher.WORKFLOW, "head_branch": PROPOSAL["branch"],
            "head_sha": PROPOSAL["head"], "pull_requests": [{"number": 108}],
            "status": "completed", "conclusion": "success", "run_number": 1,
            "run_attempt": 1, "id": 442, "html_url": "ci",
        }
        for jobs in ({"Memory tests"}, CorePublisher.JOBS):
            with self.subTest(jobs=jobs):
                api = Mock()
                api.request.side_effect = [
                    {"head": {"sha": "head"}, "state": "open"},
                    {"workflow_runs": [dict(run, head_sha="other"), run]},
                    {"jobs": [{"name": job, "conclusion": "success"} for job in jobs]},
                ]
                state, _ = CorePublisher(api).observe_ci(PROPOSAL)
                self.assertEqual(state, "passed" if jobs == CorePublisher.JOBS else "ci_failed")


class ExpandedQueueTests(unittest.TestCase):
    def test_new_profiles_have_eligible_unique_seeds(self):
        from scheduled_engine import SEEDS, eligible, expected
        for profile in ("length_boundary", "prefix_boundary", "separator_boundary", "persian_mixed"):
            with self.subTest(profile=profile):
                self.assertEqual(len(SEEDS[profile]), len(set(SEEDS[profile])))
                self.assertTrue(all(eligible(raw, profile) for raw in SEEDS[profile]))
                self.assertFalse(eligible("09000000001", profile))
                if profile != "persian_mixed":
                    self.assertTrue(all(expected(raw) is None for raw in SEEDS[profile]))

    def test_queue_has_independent_work_after_failed_mission(self):
        from scheduled_engine import parse_queue
        queue = parse_queue(json.loads((Path(__file__).resolve().parents[1] / "state/scheduled-missions.json").read_text()))
        self.assertGreaterEqual(len(queue), 6)
        ledger = MemoryLedger()
        ledger.records[queue[0]["id"]] = {"state": "validation_failed"}
        publisher = Mock()
        publisher.publish.return_value = PROPOSAL
        result = advance(queue, ledger, publisher, [123, 1], Path("."), "base",
                         Mock(return_value=["fixture"]), Mock(return_value=(True, "")))
        self.assertEqual(result[0], queue[2]["id"])
        self.assertEqual(result[1], "awaiting_ci")


class DerivedQueueTests(unittest.TestCase):
    def test_missing_profiles_are_added_once_with_stable_ids(self):
        from scheduled_engine import expand_queue, PROFILES, EXPLICIT_ONLY
        initial = [TASK, SECOND]
        expanded = expand_queue(initial)
        self.assertEqual(expanded[:2], initial)
        self.assertEqual({task["profile"] for task in expanded}, set(PROFILES) - EXPLICIT_ONLY)
        self.assertEqual(expand_queue(expanded), expanded)
        self.assertEqual(expand_queue(initial), expanded)

    def test_pending_ci_does_not_block_independent_work(self):
        from scheduled_engine import expand_queue
        queue = expand_queue([TASK, SECOND])
        ledger = MemoryLedger()
        ledger.records[TASK["id"]] = {**PROPOSAL, "state": "awaiting_ci"}
        publisher = Mock()
        publisher.observe_ci.return_value = ("awaiting_ci", "ci")
        publisher.publish.return_value = PROPOSAL
        result = advance(queue, ledger, publisher, [123, 1], Path("."), "base",
                         Mock(return_value=["fixture"]), Mock(return_value=(True, "")))
        self.assertEqual(result[0], queue[2]["id"])
        self.assertEqual(result[1], "awaiting_ci")


class ExplicitProfileTests(unittest.TestCase):
    def test_reviewed_profiles_are_explicit_only_and_queued_once(self):
        from scheduled_engine import EXPLICIT_ONLY, expand_queue
        initial = expand_queue([TASK, SECOND])
        self.assertFalse(EXPLICIT_ONLY.intersection(t["profile"] for t in initial))
        queue = json.loads((Path(__file__).resolve().parents[1] / "state/scheduled-missions.json").read_text())
        self.assertEqual(sum(t["profile"] in EXPLICIT_ONLY for t in queue), 2)
        self.assertEqual(expand_queue(queue), queue)

    def test_strict_new_profile_inputs(self):
        from scheduled_engine import eligible, expected, SEEDS
        for profile in ("bidi_controls", "confusable_plus"):
            self.assertTrue(all(eligible(v, profile) and expected(v) is None for v in SEEDS[profile]))
            for raw in ("09000000001", "09123456789", None, "\u200e09123456789", "\uff0b989123456789", "0900\u200e0000001ABC"):
                self.assertFalse(eligible(raw, profile))
        self.assertFalse(eligible("\u200e09000000001", "confusable_plus"))
        self.assertFalse(eligible("\uff0b989000000001", "bidi_controls"))
        self.assertFalse(eligible("\u200e09000000001", "unsupported_unicode"))

    def test_fixed_renderer_and_mock_provider_for_both_profiles(self):
        from scheduled_engine import SEEDS
        for profile, novel in (
            ("bidi_controls", ["\u202e09000000004", "+989000000005\u2066"]),
            ("confusable_plus", ["\uff0b989000000004", "\ufe62989000000005"]),
        ):
            with self.subTest(profile=profile):
                task = {"id": "CORE-CLUB-EXPLICIT", "profile": profile, "after": None}
                provider = Mock(return_value=json.dumps(novel))
                cases = generated_cases(task, "", provider)
                self.assertEqual(provider.call_count, 4)
                self.assertEqual(len(cases), len(SEEDS[profile]) + 2)
                self.assertIn("normalize_mobile", render(cases))
                self.assertTrue(all(v is not None for v in cases))
