import unittest
from unittest.mock import patch
from sol_adapter import execute_synthetic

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
