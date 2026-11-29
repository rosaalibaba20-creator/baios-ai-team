import unittest
from unittest.mock import Mock
from engineering_generator import generate_patch

class EngineeringGeneratorTests(unittest.TestCase):
    def test_valid_proposal(self):
        path = "tests/tests/test_example.py"
        provider = Mock(return_value='{"tests/tests/test_example.py":"x=1"}')
        self.assertEqual(generate_patch("Synthetic example", {path}, "test", provider), {path: "x=1"})

    def test_duplicate_and_outside_scope(self):
        path = "tests/tests/test_example.py"
        for raw in ('{"tests/tests/test_example.py":"x=1","tests/tests/test_example.py":"x=2"}',
                    '{"src/domains/customer_club/report.py":"x=1"}'):
            with self.assertRaises(ValueError):
                generate_patch("Synthetic example", {path}, "test", Mock(return_value=raw))
