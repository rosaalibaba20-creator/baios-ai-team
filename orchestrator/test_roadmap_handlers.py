import json
import unittest
from unittest.mock import Mock
from roadmap_handlers import ALLOWED, consent_handler, validate_consent_cases

class RoadmapHandlerTests(unittest.TestCase):
    def test_adapter_returns_only_approved_labels(self):
        adapter = Mock(return_value=json.dumps(sorted(ALLOWED)))
        generate, validate = consent_handler("synthetic", adapter)
        self.assertEqual(validate(generate("")), (True, ""))
        adapter.assert_called_once()

    def test_reject_untrusted_output(self):
        for value in (None, {}, ["import os"], [*ALLOWED, "false"], [1]):
            self.assertFalse(validate_consent_cases(value)[0])
