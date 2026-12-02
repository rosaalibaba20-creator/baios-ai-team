"""Reviewed, deterministic Shared Kernel compatibility contract.

Not registered for live provider execution. No product code changes.
"""
TEST_PATH = "tests/tests/test_baios_engineering_shared_kernel.py"
TRUSTED_TEST = """import unittest
from dataclasses import FrozenInstanceError
from datetime import UTC, date, datetime
from shared.entities.base_entity import BaseEntity
from shared.events.domain_event import DomainEvent
from shared.result import Success, Failure
from shared.value_objects.date_range import DateRange

class ExampleEvent(DomainEvent):
    event_type = "synthetic.example"
    def to_payload(self):
        return {"count": 1}

class SharedKernelCompatibilityTests(unittest.TestCase):
    def test_event_metadata_and_payload(self):
        stamp = datetime(2026, 1, 1, tzinfo=UTC)
        event = ExampleEvent(event_id="synthetic-1", occurred_at=stamp)
        self.assertEqual(event.event_id, "synthetic-1")
        self.assertEqual(event.occurred_at, stamp)
        self.assertEqual(event.to_payload(), {"count": 1})
        self.assertEqual(ExampleEvent().occurred_at.utcoffset().total_seconds(), 0)
    def test_abstract_event_requires_payload(self):
        with self.assertRaises(TypeError):
            DomainEvent()
    def test_entity_timestamps(self):
        entity = BaseEntity()
        self.assertEqual(entity.created_at.utcoffset().total_seconds(), 0)
        self.assertEqual(entity.updated_at.utcoffset().total_seconds(), 0)
    def test_result_variants_are_frozen(self):
        success, failure = Success(7), Failure("synthetic")
        self.assertEqual(success.value, 7)
        self.assertEqual(failure.error, "synthetic")
        with self.assertRaises(FrozenInstanceError):
            success.value = 8
        with self.assertRaises(FrozenInstanceError):
            failure.error = "other"
    def test_date_range_boundaries(self):
        start, end = date(2026, 1, 1), date(2026, 1, 3)
        self.assertEqual(DateRange(start, start).duration_days, 0)
        self.assertEqual(DateRange(start, end).duration_days, 2)
        with self.assertRaises(ValueError):
            DateRange(end, start)
"""

def reviewed_shared_manifest(changes):
    if type(changes) is not dict or changes != {TEST_PATH: TRUSTED_TEST}:
        return None
    return {TEST_PATH: TRUSTED_TEST}
