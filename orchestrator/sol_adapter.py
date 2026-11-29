"""SOL adapter with owner-authorized throughput mode."""
import os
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
        subprocess.run(["codex", "exec", "--skip-git-repo-check",
                        "--sandbox", "read-only", "--output-last-message",
                        str(output), prompt], cwd=work, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=300, check=True)
        result = output.read_text()
        if not result.strip() or len(result) > 12000:
            raise RuntimeError("Invalid SOL response")
        return result
