# Controlled recovery authorization proposal

Status: proposed; not an authorization to execute.

Evidence: PR16 merge 7f01b3450ee61c60a8a49a74cd043b66f2846f6d; live probe run 46882605283, job 143465314516, attempt 1, SOL_CONTRACT_PROBE_PASSED. CLI-reported input 15136 (cached 10752), output 741. Probe ran in a synthetic isolated workspace, not production Core.

Eligible historical record must match exactly:
- mission: club-report-summary
- state: quarantined
- owner: [46881229571, 1]
- base: 82e17e0881ef7a1d8114281f4f8babe7a77a6574
- recovery_batches: 1
- attempt: 2
- last_failure: manifest_review

Proposed new authorization ID: club-report-summary-pr16-probe-46882605283.

Require explicit owner approval of one additional live proposal and subsequent validated draft Core PR publication. Preserve the entire historical record in a durable checkpoint before calling SOL. Increment, never reset, recovery count. Consume authorization atomically with the generating checkpoint; never repeat on interruption, failure, or rerun. Only the exact approved mission and Core base are eligible. Keep all existing manifest and Docker acceptance controls. No automatic merge. Never reinterpret a failed historical run as successful.

Existing quarantined record remains unchanged until reviewed implementation and explicit approval. No production dispatch or Cloudflare mutation is authorized by this document.
