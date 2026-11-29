"""Validate declarative SOL candidates against real Core; never execute generated code."""
import json
import re
import subprocess
import sys
from pathlib import Path
from autonomous_engine import execute_mission
from sol_adapter import execute_synthetic

BRIEF = """Return only a JSON array of 6 to 20 synthetic Iranian mobile strings.
Include Persian digits, ASCII digits, local and +98 prefixes, and malformed values.
Use fictional numbers only. No code, no personal data."""

def expected(raw):
    translated = raw.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    return "+98" + translated[-10:] if re.fullmatch(r"(?:0|\+98)9[0-9]{9}", translated) else None

def validate_cases(candidate, core):
    try:
        cases = json.loads(candidate)
        if not isinstance(cases, list) or not 6 <= len(cases) <= 20:
            return False, "Return 6 to 20 strings"
        if any(type(s) is not str or len(s) > 32 or not re.fullmatch(r"[0-9۰-۹+ A-Za-z-]*", s) for s in cases):
            return False, "Invalid string schema"
        if len(set(cases)) != len(cases):
            return False, "Duplicate cases"
        results = [expected(s) for s in cases]
        if None not in results or not any(x is not None for x in results):
            return False, "Include valid and invalid cases"
    except (ValueError, TypeError):
        return False, "Invalid JSON"
    script = """
import json, sys
sys.path.insert(0, 'src')
from domains.customer_club.membership import normalize_mobile
for raw, expected in json.load(sys.stdin):
    try:
        actual = normalize_mobile(raw)
    except ValueError:
        actual = None
    if actual != expected:
        sys.exit(1)
"""
    result = subprocess.run([sys.executable, "-I", "-c", script], cwd=core,
                            input=json.dumps(list(zip(cases, results))), text=True,
                            capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin"})
    return (True, "") if result.returncode == 0 else (False, "Core regression mismatch")

def main():
    root = Path(__file__).resolve().parents[1]
    core = Path(sys.argv[1]).resolve()
    policy = json.loads((root / "state/budget-policy.json").read_text())
    def generate(feedback):
        return execute_synthetic(BRIEF + "\n" + feedback, ledger="unused",
            call_id="core-repair", maximum_cents=1, policy=policy)
    def publish(candidate):
        Path("validated-core-cases.json").write_text(json.dumps(json.loads(candidate), ensure_ascii=False))
        return "validated-core-cases.json"
    outcome = execute_mission(generate, lambda c: validate_cases(c, core), publish,
                              lambda o: print(json.dumps(o.__dict__)))
    return 0 if outcome.status == "published" else 1

if __name__ == "__main__":
    sys.exit(main())
