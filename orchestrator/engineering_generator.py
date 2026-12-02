"""Generate untrusted engineering proposals from synthetic specifications only."""
import json
import re
from patch_manifest import validate_manifest
from sol_adapter import execute_synthetic
from publication_review import SOURCE, TEST

def generate_patch(spec, allowed_paths, call_id, provider=execute_synthetic):
    paths = sorted(allowed_paths)
    prompt = ("Return a JSON object mapping approved Python file paths to complete "
              "proposed file contents. Return exactly one JSON object, without prose. No shell commands, credentials or real data. "
              "Use only this synthetic specification: " + spec
              + "\nApproved paths: " + json.dumps(paths))
    if set(paths) == {SOURCE, TEST}:
        prompt += (
            "\nMandatory publication policy: source must contain exactly one function "
            "summarize_counts(new_members, returning_members), with no imports, annotations, "
            "decorators, defaults, docstrings, assignments or helper functions. "
            "Use only if, raise, return, comparisons, and/or/not, and dictionary literals. "
            "Only names new_members, returning_members, type, int, ValueError are allowed. "
            "Only type() and ValueError() calls are allowed. Check exact type with "
            "type(new_members) is not int and the corresponding returning_members check "
            "combined with or. Reject negative counts using < 0. "
            "Use exactly the error text Invalid counts. "
            "Only integer literal 0 and string literals new_members, returning_members, "
            "Invalid counts are needed in source. Return both approved complete files; "
            "test file will be replaced by trusted tests before publication."
        )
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
    if not isinstance(raw, str) or len(raw) > 12000:
        raise ValueError("Invalid proposal response")
    raw = raw.strip()
    # Accept only a complete, single JSON fence; never extract JSON from prose.
    fenced = re.fullmatch(r"\x60{3}(?:json)?[ \t]*\r?\n(.*?)\r?\n\x60{3}", raw, flags=re.DOTALL)
    if fenced:
        raw = fenced.group(1)
    changes = json.loads(raw, object_pairs_hook=unique)
    validate_manifest(changes, allowed_paths)
    if set(changes) != set(allowed_paths):
        raise ValueError("All mission files must be supplied")
    return changes
