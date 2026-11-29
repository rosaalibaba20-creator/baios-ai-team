"""First bounded SOL handler: synthetic consent regression cases."""
import json
from sol_adapter import execute_synthetic

ALLOWED = {"null", "false", "zero", "one", "true_string", "empty_list", "empty_dict"}
POLICY = {"live_execution_enabled": True,
          "cost_policy": "owner_authorized_no_per_call_cost_gate"}

def validate_consent_cases(candidate):
    if not isinstance(candidate, list) or not all(isinstance(x, str) for x in candidate):
        return False, "Return a JSON list of case labels"
    if len(candidate) != len(set(candidate)) or set(candidate) != ALLOWED:
        return False, "Return each allowed label exactly once"
    return True, ""

def consent_handler(call_id, adapter=execute_synthetic):
    def generate(feedback):
        prompt = ("Return only a JSON array containing each of these fictional consent "
                  "test labels exactly once: " + ", ".join(sorted(ALLOWED))
                  + ". Do not output code or personal data.")
        if feedback:
            prompt += " Previous output was invalid; follow the JSON format."
        raw = adapter(prompt, ledger=None, call_id=call_id, maximum_cents=1, policy=POLICY)
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return None
    return generate, validate_consent_cases
