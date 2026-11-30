import contextlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from sol_adapter import execute_synthetic, report_evidence, usage_evidence

class SolAdapterTests(unittest.TestCase):
    @patch("sol_adapter.subprocess.run")
    def test_disabled_never_calls_provider(self, run):
        with self.assertRaisesRegex(RuntimeError, "disabled"):
            execute_synthetic("synthetic", ledger="unused", call_id="1",
                              maximum_cents=1, policy={})
        run.assert_not_called()

    @patch("sol_adapter.subprocess.run")
    def test_unverified_ledger_never_calls_provider(self, run):
        with self.assertRaisesRegex(RuntimeError, "gates"):
            execute_synthetic("synthetic", ledger="unused", call_id="1",
                              maximum_cents=1, policy={"live_execution_enabled": True},
                              verified_provider_cap=True)
        run.assert_not_called()

    def test_usage_extracts_only_valid_completed_turns(self):
        events = [
            "not JSON", "null",
            json.dumps({"type": "turn.completed", "usage": {
                "input_tokens": 10, "cached_input_tokens": 2, "output_tokens": 5},
                "private_payload": "DO NOT LOG"}),
            json.dumps({"type": "turn.completed", "usage": {
                "input_tokens": 4, "cached_input_tokens": 0, "output_tokens": 1}}),
            json.dumps({"type": "turn.completed", "usage": {
                "input_tokens": 1, "cached_input_tokens": 2, "output_tokens": 1}}),
            json.dumps({"type": "turn.completed", "usage": {
                "input_tokens": True, "cached_input_tokens": 0, "output_tokens": 3}}),
        ]
        self.assertEqual(usage_evidence(events), {
            "input_tokens": 14, "cached_input_tokens": 2, "output_tokens": 6})

    def test_missing_usage_is_unknown_not_zero(self):
        self.assertIsNone(usage_evidence(['{"type": "turn.started"}']))

    def test_report_redacts_unrecognized_call_id(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            report_evidence("unapproved secret identifier", "completed")
        self.assertEqual(json.loads(stream.getvalue())["call_id"], "redacted")
        self.assertNotIn("secret", stream.getvalue())

    @patch.dict("os.environ", {"ASTRA_API_KEY": "test-only-placeholder"})
    @patch("sol_adapter.subprocess.run")
    def test_success_logs_counters_but_not_raw_events_or_response(self, run):
        def fake(args, **kwargs):
            self.assertIn("--json", args)
            Path(args[args.index("--output-last-message") + 1]).write_text("raw response")
            kwargs["stdout"].write(json.dumps({"type": "turn.completed",
                "usage": {"input_tokens": 12, "cached_input_tokens": 0, "output_tokens": 3},
                "raw": "private raw event"}) + "\n")
        run.side_effect = fake
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            result = execute_synthetic("synthetic private prompt", ledger=None,
                call_id="CORE-CLUB-BOUNDARY-001-architect", maximum_cents=1,
                policy={"live_execution_enabled": True,
                        "cost_policy": "owner_authorized_no_per_call_cost_gate"})
        self.assertEqual(result, "raw response")
        records = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual([r["status"] for r in records], ["started", "completed"])
        self.assertEqual(records[-1]["usage"]["output_tokens"], 3)
        self.assertRegex(records[0]["invocation_id"], r"^[0-9a-f]{32}$")
        self.assertEqual(records[0]["invocation_id"], records[1]["invocation_id"])
        self.assertEqual(records[0]["usage_status"], "unknown")
        self.assertEqual(records[1]["usage_status"], "cli_reported")
        for secret in ("private raw event", "raw response", "private prompt", "test-only-placeholder"):
            self.assertNotIn(secret, stream.getvalue())

    @patch.dict("os.environ", {"ASTRA_API_KEY": "test-only-placeholder"})
    @patch("sol_adapter.subprocess.run", side_effect=RuntimeError("test failure"))
    def test_failure_does_not_claim_usage(self, run):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            with self.assertRaises(RuntimeError):
                execute_synthetic("synthetic", ledger=None, call_id="1", maximum_cents=1,
                    policy={"live_execution_enabled": True,
                            "cost_policy": "owner_authorized_no_per_call_cost_gate"})
        records = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual([r["status"] for r in records], ["started", "failed"])
        self.assertIsNone(records[-1]["usage"])

    @patch.dict("os.environ", {"GITHUB_RUN_ID": "123456", "GITHUB_RUN_ATTEMPT": "2"})
    def test_run_provenance_and_distinct_invocations(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            report_evidence("club-report-summary-1", "started", invocation_id="a" * 32)
            report_evidence("club-report-summary-1", "started", invocation_id="b" * 32)
        records = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(records[0]["run_id"], "123456")
        self.assertEqual(records[0]["run_attempt"], "2")
        self.assertNotEqual(records[0]["invocation_id"], records[1]["invocation_id"])

    @patch.dict("os.environ", {"GITHUB_RUN_ID": "private text"})
    def test_invalid_provenance_is_not_logged(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            report_evidence("club-report-summary-1", "started", invocation_id="private text")
        record = json.loads(stream.getvalue())
        self.assertIsNone(record["run_id"])
        self.assertIsNone(record["invocation_id"])
        self.assertNotIn("private text", stream.getvalue())
