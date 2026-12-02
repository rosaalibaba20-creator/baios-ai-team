# PR14 release gate — 2026-12-02

Reviewed candidate: 7ca32065e1b960b94efc8ce103f78c3679bea931
Team main baseline: 85431b3794788adacf8cec16f09caedce3b94d9c
Evidence: https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/46878802469
102 Python and 25 JS tests passed; isolated Docker smoke passed. Cycle skipped.

## Decision: HOLD production release

- Engineering recovery permits one additional bounded batch (two proposals), with durable checkpoint and quarantine. Ambiguous provider failure is not replayed.
- RC3 review is read-only; dispatch is hard-disabled. Do not deploy it as a replacement for the current continuity Worker.
- RC3 target SHA is still the old Team baseline. Approval review cannot succeed for the new Team release until the target is explicitly pinned.
- RC3 sandbox deployment was accepted, but actual Worker execution was not demonstrated. Synthetic integration tests do not replace that evidence.
- GitHub review and thread lists were empty at review time. This author-side review is not independent approval.
- Historical failed mission and watchdog latch must remain intact until coordinated release. No manual ledger reset.
- The current workflow may execute the recovery batch on a native schedule after merge; therefore merge is an operational action, not merely a documentation change.

## Coordinated release order

1. Independent review of exact candidate, recovery side effects and public ledger policy.
2. Verify unchanged Core and Team baselines, exact-head CI, no active engine execution; record production watchdog config and state.
3. Approve a bounded operational recovery window; pause Team fallback dispatch without interrupting Core continuity. Do not enable global auto-merge.
4. Merge reviewed Team candidate; identify actual new main SHA and validate main CI. Reconcile whether native scheduling has already claimed the mission before requesting a new execution.
5. Observe one first-attempt actual Team cycle; verify durable owner and recovery counter, sanitized SOL usage, candidate manifest, and exact Core PR CI. Quarantine on bounded failure or ambiguous execution.
6. Keep failed-run history immutable. Only reconcile watchdog latch with explicit reviewed evidence and CAS; never infer success from time or reruns.
7. Pin the new baseline and test the replacement Worker independently before deploying it. Re-enable fallback only after explicit release gates.
8. Start a new 24-hour native acceptance window after both exact baselines pass; fallback runs and skipped jobs do not count.

No live deployment, dispatch, merge, or ledger mutation was performed by this review.
