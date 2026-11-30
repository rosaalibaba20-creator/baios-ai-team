"""SOL adapter with owner-authorized throughput mode."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from live_budget import reserve

CONFIG = """model = "gpt-6.1-sol"
model_provider = "xingchi"
approval_policy = "never"
sandbox_mode = "read-only"
[model_providers.xingchi]
name = "XingchiAPI"
base_url = "https://api.xingchiapi.com/v1"
env_key = "ASTRA_API_KEY"
wire_api = "responses"
requires_openai_auth = false
supports_websockets = false
"""

def usage_evidence(events):
    """Extract only validated aggregate counters from Codex JSON events."""
    totals = None
    for line in events:
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(event, dict) or event.get("type") != "turn.completed":
            continue
        usage = event.get("usage")
        if not isinstance(usage, dict):
            continue
        keys = ("input_tokens", "cached_input_tokens", "output_tokens")
        if not all(type(usage.get(k)) is int and usage[k] >= 0 for k in keys):
            continue
        if usage["cached_input_tokens"] > usage["input_tokens"]:
            continue
        if totals is None:
            totals = {k: 0 for k in keys}
        for key in keys:
            totals[key] += usage[key]
    return totals


def report_evidence(call_id, status, usage=None):
    # Never emit raw events, model output, environment variables or prompts.
    safe_id = call_id if isinstance(call_id, str) and re.fullmatch(
        r"(?:CORE-CLUB-[A-Z0-9-]{1,40}-(?:architect|developer|tester|reviewer)|club-report-summary-[12]|ROADMAP-[A-Z0-9-]{1,40}-[12])", call_id
    ) else "redacted"
    print(json.dumps({"event": "sol_call_evidence", "call_id": safe_id,
                      "status": status, "usage": usage}, sort_keys=True), flush=True)


def execute_synthetic(prompt, *, ledger, call_id, maximum_cents, policy,
                      verified_provider_cap=False, shared_ledger_verified=False):
    if policy.get("live_execution_enabled") is not True:
        raise RuntimeError("Live execution disabled")
    accelerated = policy.get("cost_policy") == "owner_authorized_no_per_call_cost_gate"
    if not accelerated and (shared_ledger_verified is not True or verified_provider_cap is not True):
        raise RuntimeError("Deployment gates not verified")
    if not os.environ.get("ASTRA_API_KEY"):
        raise RuntimeError("Provider credential unavailable")
    if not accelerated and not reserve(ledger, call_id, maximum_cents,
                   verified_provider_cap=verified_provider_cap):
        raise RuntimeError("Budget reservation denied")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "codex"
        home.mkdir()
        (home / "config.toml").write_text(CONFIG)
        work = root / "work"
        work.mkdir()
        output = root / "result.txt"
        env = {k: os.environ[k] for k in ("PATH", "ASTRA_API_KEY") if k in os.environ}
        env.update(CODEX_HOME=str(home), HOME=str(root))
        events_path = root / "events.jsonl"
        report_evidence(call_id, "started")
        try:
            with events_path.open("w", encoding="utf-8") as events:
                subprocess.run(["codex", "exec", "--json", "--skip-git-repo-check",
                                "--sandbox", "read-only", "--output-last-message",
                                str(output), prompt], cwd=work, env=env,
                               stdout=events, stderr=subprocess.DEVNULL,
                               timeout=300, check=True)
            result = output.read_text()
            if not result.strip() or len(result) > 12000:
                raise RuntimeError("Invalid SOL response")
        except Exception:
            report_evidence(call_id, "failed")
            raise
        with events_path.open(encoding="utf-8", errors="replace") as events:
            usage = usage_evidence(events)
        report_evidence(call_id, "completed", usage)
        return result
