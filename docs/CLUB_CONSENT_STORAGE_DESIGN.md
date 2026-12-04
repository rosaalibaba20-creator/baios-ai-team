# Consent evidence storage design — proposed, not executable

Core base 82e17e0881ef7a1d8114281f4f8babe7a77a6574; test-only Core PR127 head d3a025ba9a0360170dfc2bd1652279b2e71816f3.

Observed: CustomerClub.enroll checks consent is True before any dependency access. InMemoryCustomerClubRepository uses store.table("club_members") and setdefault by normalized mobile; PostgresCustomerClubRepository inserts baios_club_members ON CONFLICT (mobile) DO NOTHING. Neither Member nor these insert/select paths stores independent consent evidence. ClubMemberEnrolled contains only member_id; OutboxMessage retains request_id and occurred_at. RepositoryProvider selects memory/PostgreSQL backends and Container shares UoW.

Proposed append-only consent record: evidence_id UUID, member_id FK, purpose code, policy version, decision, recorded_at UTC, authorized actor identifier, request_id. No mobile, name, raw policy text, or credential duplication. Preserve legacy event schema. Policy text/version must be established before accepting new evidence; actor must come from authenticated request, not body. Do not infer a historic grant from joined_at or enrollment events. Do not fabricate actor or purpose.

First increment: define schema and repository contract in isolation; integrate both adapters in the same UoW only after migration review. Existing enrollment without evidence must not silently be classified as verified. Repeated enrollment must not add another initial enrollment event. Whether a repeated explicit grant constitutes a new evidence record requires a documented idempotency policy, not a silent overwrite.

Acceptance matrix:
- invalid consent: no repository, UoW or Outbox calls (PR127).
- valid enrollment: evidence and member commit atomically; injected evidence-write or Outbox failure rolls back both.
- duplicate and concurrent enrollment: one member, one initial event; evidence follows reviewed idempotency contract.
- legacy migration: old records remain unknown, FK and constraints valid, rollback/restore tested.
- authenticated actor correlation: server-derived actor/request ID; no personal fields leaked in public event.
- withdrawal: define separate decision event and permitted processing consequences before enabling; do not equate withdrawal with deletion.
- authorization and retention: specify owner/service access and applicable policy before production usage.
- memory/PostgreSQL parity, existing CI, independent security and architecture review.

No executable queue enablement; no production changes or SOL calls. PR126 remains a separate draft candidate. Full migration and audit-store inspection are prerequisites for implementation.
