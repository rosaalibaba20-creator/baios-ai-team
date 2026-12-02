"""Read-only review of a failed Watchdog dispatch followed by durable recovery.

A positive result is evidence for operator review, NOT a state transition,
dispatch authorization, or proof of native scheduling. No network or writes.
"""
from datetime import datetime
import re

TEAM_WORKFLOW = ".github/workflows/autonomous-engine.yml"

def stamp(value):
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())

def run_matches(run, run_id, sha, event, conclusion, jobs):
    return (type(run_id) is int and run_id > 0
            and run.get("id") == run_id and run.get("run_attempt") == 1
            and run.get("head_sha") == sha and run.get("head_branch") == "main"
            and run.get("path") == TEAM_WORKFLOW and run.get("event") == event
            and run.get("status") == "completed" and run.get("conclusion") == conclusion
            and jobs.get("verify") == "success" and jobs.get("cycle") == conclusion)

def review(state, reservation, failure, failure_jobs, recovery, recovery_jobs,
           ledger, core_ci, current_main, current_run, current_jobs, approval):
    """Require explicit identity matches; preserve failed historical attempts."""
    try:
        if not isinstance(approval, dict):
            return "approval_required"
        if (not all(isinstance(approval.get(key), str) and re.fullmatch(r"[0-9a-f]{40}", approval[key])
                    for key in ("old_sha", "new_sha", "recovery_sha", "core_head"))
                or type(state.get("last_dispatch_at")) is not int
                or state["last_dispatch_at"] <= 0):
            return "blocked"
        if (state["status"] != "dispatch_accepted" or state.get("last_run_id") is not None
                or state["repo"] != "baios-ai-team"
                or reservation["status"] != "dispatch_accepted"
                or reservation["repo"] != state["repo"]
                or reservation.get("workflow") != "autonomous-engine.yml"
                or reservation.get("event_type") != "recovery_request"
                or reservation.get("http") != 204
                or type(reservation.get("created_at")) is not int
                or not state["last_dispatch_at"] <= reservation["created_at"] <= state["last_dispatch_at"] + 300
                or reservation["dispatch_at"] != state["last_dispatch_at"]
                or approval["repo"] != state["repo"]
                or approval["dispatch_at"] != state["last_dispatch_at"]
                or approval["new_sha"] != current_main
                or approval["old_sha"] == current_main):
            return "blocked"
        if not run_matches(failure, approval["failed_run_id"], approval["old_sha"],
                           "workflow_dispatch", "failure", failure_jobs):
            return "blocked"
        if not state["last_dispatch_at"] - 10 <= stamp(failure["created_at"]) <= state["last_dispatch_at"] + 300:
            return "blocked"
        if not run_matches(recovery, approval["recovery_run_id"], approval["recovery_sha"],
                           "push", "success", recovery_jobs):
            return "blocked"
        if stamp(recovery["created_at"]) <= stamp(failure["created_at"]):
            return "blocked"
        if (ledger["state"] != "passed" or ledger["owner"] != [recovery["id"], 1]
                or not ledger.get("consumed_authorization") or ledger["recovery_batches"] < 1
                or ledger["prior_quarantine"]["state"] != "quarantined"
                or ledger["pr"] != approval["core_pr"] or ledger["head"] != approval["core_head"]
                or core_ci["head_sha"] != ledger["head"] or core_ci["pr"] != ledger["pr"]
                or core_ci["id"] != approval["core_ci_run_id"]
                or core_ci["status"] != "completed" or core_ci["conclusion"] != "success"
                or core_ci["event"] != "pull_request"
                or core_ci.get("path") != ".github/workflows/tests.yml"
                or core_ci.get("run_attempt") != 1
                or stamp(core_ci["created_at"]) < stamp(recovery["created_at"])
                or not {"Memory tests", "PostgreSQL integration tests"}.issubset(core_ci["successful_jobs"])):
            return "blocked"
        if not run_matches(current_run, approval["current_run_id"], current_main,
                           "push", "success", current_jobs):
            return "blocked"
        if stamp(current_run["created_at"]) < stamp(core_ci["created_at"]):
            return "blocked"
        return "eligible_for_operator_review"
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        return "blocked"
