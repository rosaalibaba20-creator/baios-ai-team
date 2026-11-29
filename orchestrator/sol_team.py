"""Parallel live smoke missions; no private source or customer data."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from sol_adapter import execute_synthetic

MISSIONS = {
    "architect": "Design a synthetic customer phone normalization algorithm. No real data.",
    "developer": "Write a Python function to normalize synthetic Iranian phone numbers.",
    "tester": "List acceptance tests for synthetic Iranian phone normalization.",
    "reviewer": "List security and correctness risks for synthetic phone normalization.",
}

def run_team(policy, execute=execute_synthetic):
    def run(item):
        role, prompt = item
        try:
            result = execute(prompt, ledger="unused", call_id=role,
                             maximum_cents=1, policy=policy)
            return role, {"status": "passed", "output": result}
        except Exception as exc:
            return role, {"status": "failed", "error_type": type(exc).__name__}
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(run, MISSIONS.items()))

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    policy = json.loads((root / "state/budget-policy.json").read_text())
    results = run_team(policy)
    Path("sol-team-result.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({k:v["status"] for k,v in results.items()}))
    raise SystemExit(0 if all(v["status"] == "passed" for v in results.values()) else 1)
