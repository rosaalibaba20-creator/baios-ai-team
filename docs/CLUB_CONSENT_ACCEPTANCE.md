# Club consent — scoped engineering acceptance

Status: proposed; not enabled. Evidence from Core main inspected 2026-12-02:
- src/presentation/customer_club_api.py: EnrollMemberRequest.consent is StrictBool; enroll route forwards request ID, but not actor to enroll.
- src/application/use_cases/customer_club.py: consent is True required before member creation; insertion and initial enrollment event run in unit of work; duplicate member reused.
- src/domains/customer_club/membership.py: Member stores member_id, mobile, first_name, joined_at.
- src/domains/customer_club/events.py: ClubMemberEnrolled payload only member_id; do not change legacy payload casually.
- tests/tests/test_customer_club.py: memory and PostgreSQL tests for refusal, duplicate, concurrency, rollback, request ID and role checks.

First bounded test-only increment (proposed): test direct use case refusal before any repository, UoW or outbox access for False, None, 0, 1, "true"; explicit True continues to existing path. Use synthetic data and mocks; no source changes or real customer data. Trusted deterministic tests must be authored independently, run against exact Core base and full CI; no provider calls needed for this initial deterministic guard. Do not claim missing test coverage until full relevant test inventory checked.

Consent evidence design (separate subsequent reviewed change): purpose and policy version, explicit decision, recorded timestamp, authorized actor and request correlation; associate with member without copying phone/name into event or audit payload. Historical membership must not be backfilled as verified consent. Clarify revocation semantics, retention, access, event compatibility, migration and rollback before schema changes. No external messages, no production records.

Acceptance: denied enrollment has no member or event side effect; duplicate normalized enrollment never creates another member or initial enrollment event; evidence write and enrollment must be atomic if evidence is implemented; existing legacy records and event consumers remain compatible. Memory and PostgreSQL coverage; independent review before merge.

Existing PR126 remains draft; runtime state passed, CI 46891710985. No authorization reset, no auto-merge. This plan does not enable any mission.
