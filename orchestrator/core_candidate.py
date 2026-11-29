"""Generate a candidate only; never execute provider output in credentialed process."""
import json
from pathlib import Path
from sol_adapter import execute_synthetic

BRIEF = """Produce a standalone Python pytest test module for Iranian mobile number
normalization requirements: Persian and ASCII digits, 09 and +98 forms,
reject malformed numbers. Use a hypothetical normalize_phone function.
Return only Python source, no markdown. Do not request private source or credentials."""

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    policy = json.loads((root / "state/budget-policy.json").read_text())
    candidate = execute_synthetic(BRIEF, ledger="unused", call_id="CORE-CLUB-001-candidate",
                                  maximum_cents=1, policy=policy)
    Path("core-candidate.txt").write_text(candidate)
