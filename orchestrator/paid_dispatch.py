"""Provider-independent dispatch boundary; no network or credentials here."""
from live_budget import reserve

def dispatch(path, call_id, maximum_cents, invoke, *, verified_provider_cap=False):
    """Reserve before invoking. Exceptions retain reservation; never retry blindly."""
    if not isinstance(call_id, str) or not call_id.strip():
        raise ValueError("Nonempty request ID required")
    if not callable(invoke):
        raise TypeError("Callable provider required")
    if not reserve(path, call_id, maximum_cents,
                   verified_provider_cap=verified_provider_cap):
        raise RuntimeError("Duplicate request or exhausted budget")
    return invoke()
