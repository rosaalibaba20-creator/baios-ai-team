"""Offline composition of independent roles with the paid dispatch boundary."""
from role_batch import run_roles
from paid_dispatch import dispatch

def execute_batch(path, requests, invoke, *, verified_provider_cap=False, max_workers=4):
    """Each request is (stable call ID, maximum cents, sanitized prompt).
    The caller must establish provider cap and review prompts before calling.
    """
    if not callable(invoke):
        raise TypeError("Callable provider required")
    if not verified_provider_cap:
        raise ValueError("Provider cap not verified")
    roles = {}
    for name, (call_id, cents, prompt) in requests.items():
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Empty prompt")
        def run(call_id=call_id, cents=cents, prompt=prompt):
            return dispatch(path, call_id, cents, lambda: invoke(prompt),
                            verified_provider_cap=verified_provider_cap)
        roles[name] = run
    return run_roles(roles, max_workers=max_workers)
