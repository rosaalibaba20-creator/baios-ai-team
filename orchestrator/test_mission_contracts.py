import unittest
from unittest.mock import Mock
from mission_contracts import CONTRACTS, resolve_contract
from engineering_cycle import advance_engineering
from publication_review import SOURCE, TEST


class MissionContractTests(unittest.TestCase):
    def setUp(self):
        self.task = {"id": "club-report-summary", "gate": "engineering",
                     "execution": "enabled", "allowed_paths": [SOURCE, TEST]}

    def test_exact_contract(self):
        self.assertIs(resolve_contract(self.task), CONTRACTS["club-report-summary"])

    def test_registry_immutable(self):
        with self.assertRaises(TypeError):
            CONTRACTS["unknown"] = None

    def test_invalid_contracts_block_before_side_effects(self):
        variants = [
            {"id": "club-consent"},
            {"gate": "owner"},
            {"execution": "not_enabled"},
            {"allowed_paths": [SOURCE]},
            {"allowed_paths": [SOURCE, TEST, "src/unapproved.py"]},
            {"allowed_paths": [SOURCE, TEST, TEST]},
            {"allowed_paths": [SOURCE, None]},
            {"allowed_paths": SOURCE},
        ]
        for changes in variants:
            with self.subTest(changes=changes):
                ledger, publisher, generator, validator = Mock(), Mock(), Mock(), Mock()
                with self.assertRaises(ValueError):
                    advance_engineering(dict(self.task, **changes), ledger, publisher,
                                        [1, 1], None, "base", "image",
                                        generate=generator, validate=validator)
                for dependency in (ledger, publisher, generator, validator):
                    self.assertEqual(dependency.mock_calls, [])
