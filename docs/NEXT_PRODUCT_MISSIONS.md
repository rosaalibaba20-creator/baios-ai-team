# Next product missions — preparation only

Source: Core docs/PRODUCT_ROADMAP_FA.md, main 82e17e0881ef7a1d8114281f4f8babe7a77a6574.
Existing product candidate: Core PR126, exact head 31a7e76db037872df3865cb356f8c80d6116cf94, CI 46891710985. Draft; not merged.

The official near-term order is staging recovery/monitoring, consent and returning-member semantics, then read-only A1. Do not claim staging acceptance from CI.

| Existing mission | Preparation | Required acceptance before enabling |
|---|---|---|
| core-recovery / outbox-monitor | Staging restart and rollback rehearsal; synthetic records only | Audit continuity, transaction effects, retry/dead-letter evidence and actual staging monitoring; staging access required |
| club-consent | Audit current membership and duplicate tests, then propose scoped regression-only fixtures | No membership without consent; normalized duplicate handling; existing behavior and audit preserved; trusted independent tests |
| club-baseline | Document unique returning-member definition and synthetic owner-report examples | Owner validates counting semantics and comparable baseline; no real customer data |
| role-matrix | Audit seller/owner/service boundaries | Deny unauthorized report reads and invalid identity; request-linked audit; independent negative tests |
| a1-owner | Design read-only aggregate recommendation with no-data fallback | Explainable reason, period, role and audit; no outbound action, no raw personal data; gateway/fallback if model used |

All remain disabled until a mission-specific allowlist, trusted harness, exact base, publication review, bounded provider calls and regression tests exist. No A4, no auto-merge, no resetting consumed authorization. Preserve PR126 and historical quarantine. This document does not itself enable handlers or authorize staging actions.
