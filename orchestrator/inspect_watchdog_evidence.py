"""Inspect a historical evidence snapshot; never contact GitHub or mutate Cloudflare."""
import argparse
import json
from pathlib import Path
from watchdog_rearm_evidence import review

FIELDS = ("state", "reservation", "failure", "failure_jobs", "recovery",
          "recovery_jobs", "ledger", "core_ci", "current_main", "current_run", "current_jobs")

def inspect_snapshot(data):
    try:
        args = [data[key] for key in FIELDS]
        # A candidate is a consistency check only; never treat it as authorization.
        candidate = review(*args, data.get("candidate"))
        return {"candidate_consistent": candidate == "eligible_for_operator_review",
                "authorization": "not_granted",
                "production_mutation": False,
                "native_schedule_pass": False}
    except (KeyError, TypeError, AttributeError):
        return {"candidate_consistent": False, "authorization": "not_granted",
                "production_mutation": False, "native_schedule_pass": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    result = inspect_snapshot(json.loads(args.snapshot.read_text(encoding="utf-8")))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["candidate_consistent"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
