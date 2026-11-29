"""Generate untrusted engineering proposals from synthetic specifications only."""
import json
from patch_manifest import validate_manifest
from sol_adapter import execute_synthetic

def generate_patch(spec, allowed_paths, call_id, provider=execute_synthetic):
    paths = sorted(allowed_paths)
    prompt = ("Return a JSON object mapping approved Python file paths to complete "
              "proposed file contents. No shell commands, credentials or real data. "
              "Use only this synthetic specification: " + spec
              + "\nApproved paths: " + json.dumps(paths))
    raw = provider(prompt, ledger=None, call_id=call_id, maximum_cents=1,
                   policy={"live_execution_enabled": True,
                           "cost_policy": "owner_authorized_no_per_call_cost_gate"})
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate output key")
            result[key] = value
        return result
    changes = json.loads(raw, object_pairs_hook=unique)
    validate_manifest(changes, allowed_paths)
    return changes
