"""Run independent trusted checks concurrently, without provider calls."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
from pathlib import Path

def run_checks(root):
    root = Path(root)
    checks = {
        "manager": [sys.executable, "orchestrator/manager.py"],
        "regression": [sys.executable, "-m", "unittest", "discover", "-s", "orchestrator"],
    }
    def run(item):
        name, command = item
        try:
            result = subprocess.run(command, cwd=root, capture_output=True, timeout=120)
            return name, {"status": "passed" if result.returncode == 0 else "failed",
                          "exit_code": result.returncode}
        except (OSError, subprocess.TimeoutExpired):
            return name, {"status": "failed", "exit_code": None}
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(run, checks.items()))

if __name__ == "__main__":
    import json
    results = run_checks(Path(__file__).resolve().parents[1])
    print(json.dumps(results))
    sys.exit(0 if all(v["status"] == "passed" for v in results.values()) else 1)
