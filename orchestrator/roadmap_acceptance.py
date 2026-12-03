"""Proposed fail-closed acceptance writer for explicitly reviewed roadmap candidates.

The caller must supply trusted, independently reviewed PR pins and reviewer IDs.
This module is not yet connected to the live scheduler.
"""
import re


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def valid_acceptance_receipt(mission, record):
    """Validate durable receipt shape and binding, not its cryptographic origin."""
    if not isinstance(record, dict) or record.get("state") != "accepted":
        return False
    receipt = record.get("acceptance")
    if not isinstance(receipt, dict):
        return False
    if (type(receipt.get("version")) is not int or receipt["version"] != 1
            or receipt.get("mission") != mission
            or receipt.get("repository") != "rosaalibaba20-creator/baios-core"
            or type(record.get("pr")) is not int or record["pr"] <= 0
            or type(receipt.get("pr")) is not int or receipt["pr"] != record["pr"]
            or not _sha(record.get("head")) or receipt.get("head") != record["head"]
            or not _sha(receipt.get("merge")) or not _sha(receipt.get("observed_main"))):
        return False
    reviewers = receipt.get("reviewer_ids")
    if (not isinstance(reviewers, list) or not reviewers
            or any(type(uid) is not int or uid <= 0 for uid in reviewers)
            or len(reviewers) != len(set(reviewers))):
        return False
    ci = receipt.get("ci")
    return (isinstance(ci, str) and re.fullmatch(
        r"https://github\.com/rosaalibaba20-creator/baios-core/actions/runs/[1-9][0-9]*(?:/attempts/[1-9][0-9]*)?", ci
    ) is not None)


def accept_reviewed_mission(mission, ledger, publisher, *, expected_pr, expected_head, reviewer_ids):
    """Record acceptance only after independently reviewed, exact-head CI and merge.

    Returns a reason on refusal; transport failures propagate without ledger writes.
    Only a reviewed caller/configuration may provide the pins or reviewer allowlist.
    """
    if not re.fullmatch(r"IN33-0[1-6]", mission):
        return "unsupported_mission"
    if (type(expected_pr) is not int or expected_pr <= 0 or not _sha(expected_head)
            or not reviewer_ids or any(type(i) is not int or i <= 0 for i in reviewer_ids)):
        return "missing_authorization"
    record = ledger.records.get(mission, {})
    if record.get("state") == "accepted":
        if record.get("pr") != expected_pr or record.get("head") != expected_head:
            return "candidate_changed"
        return "already_accepted" if valid_acceptance_receipt(mission, record) else "invalid_acceptance_receipt"
    if record.get("state") != "passed":
        return "awaiting_ci"
    if record.get("pr") != expected_pr or record.get("head") != expected_head:
        return "candidate_changed"
    api = publisher.api
    if api.repository != "rosaalibaba20-creator/baios-core":
        return "wrong_repository"
    pull = api.request(f"pulls/{expected_pr}")
    if (pull.get("number") != expected_pr
            or pull.get("head", {}).get("sha") != expected_head
            or pull.get("head", {}).get("ref") != record.get("branch")
            or pull.get("base", {}).get("ref") != "main"
            or pull.get("base", {}).get("repo", {}).get("full_name") != api.repository):
        return "candidate_changed"
    merge = pull.get("merge_commit_sha")
    if pull.get("merged") is not True or pull.get("state") != "closed" or not _sha(merge):
        return "awaiting_merge"
    author = pull.get("user", {}).get("id")
    if type(author) is not int:
        return "missing_author"
    reviews = api.request(f"pulls/{expected_pr}/reviews?per_page=100")
    # Do not silently ignore a second page or malformed review evidence.
    if not isinstance(reviews, list) or len(reviews) >= 100:
        return "incomplete_reviews"
    latest = {}
    for review in reviews:
        uid = (review.get("user") or {}).get("id")
        rid = review.get("id")
        state = review.get("state")
        if type(uid) is not int or type(rid) is not int:
            return "incomplete_reviews"
        if state not in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            continue
        if uid not in latest or rid > latest[uid]["id"]:
            latest[uid] = review
    if any(r["state"] == "CHANGES_REQUESTED" for r in latest.values()):
        return "changes_requested"
    approved = sorted(uid for uid, r in latest.items()
        if uid != author and uid in reviewer_ids and r["state"] == "APPROVED"
        and r.get("commit_id") == expected_head)
    if not approved:
        return "awaiting_independent_review"
    ci_state, ci_url = publisher.observe_ci(record)
    if ci_state != "passed" or not ci_url:
        return "awaiting_verified_ci"
    main = api.request("git/ref/heads/main").get("object", {}).get("sha")
    if not _sha(main):
        return "missing_main_head"
    comparison = api.request(f"compare/{merge}...{main}")
    if (comparison.get("status") not in {"ahead", "identical"}
            or comparison.get("merge_base_commit", {}).get("sha") != merge):
        return "merge_not_on_main"
    accepted = {**record, "state": "accepted", "acceptance": {
        "version": 1, "mission": mission, "repository": api.repository,
        "pr": expected_pr, "head": expected_head,
        "merge": merge, "observed_main": main, "reviewer_ids": approved,
        "ci": ci_url,
    }}
    if not valid_acceptance_receipt(mission, accepted):
        return "invalid_acceptance_receipt"
    ledger.save(mission, accepted)
    return "accepted"
