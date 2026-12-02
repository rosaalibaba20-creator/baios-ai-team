# Event envelope compatibility: pinned Core baseline

Baseline: 82e17e0881ef7a1d8114281f4f8babe7a77a6574

## Inventory
- DomainEvent: event_id, occurred_at, event_type and domain payload.
- OutboxMessage.from_event: event_id becomes message_id, occurred_at becomes created_at; request_id is separately supplied.
- PostgreSQL Outbox stores request_id, message_id, event_type, payload and created_at; conflict updates only delivery state.
- OutboxProcessor._build_event reconstructs event_id and occurred_at from persisted fields; request_id is not forwarded to the event constructor.
- EventDispatcher uses event_id for duplicate detection via processed-event storage.
- No explicit schema version, correlation_id or causation_id exists in this envelope.

## Boundaries
Do not reinterpret request_id as causation or silently claim complete correlation.
Do not add schema fields or change event constructors in this validation-only PR.
Preserve existing event identifiers, payloads, UTC timestamps, retry and rollback behavior.
Any future versioned envelope requires an additive migration, legacy decoding, compatibility tests across all registered event types, backup/restore tests and an independent review.

## Next acceptance
Validate current metadata roundtrip, duplicate suppression, unknown event failure and retry behavior using synthetic data.
Explicitly keep version/correlation/causation propagation unresolved until the source contract changes.
