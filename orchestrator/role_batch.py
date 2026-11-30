"""Independent offline role execution with bounded parallelism and isolated failures."""
from concurrent.futures import ThreadPoolExecutor, as_completed

def run_roles(roles, max_workers=4, on_result=None):
    """Run independent callables; dependent roles must be submitted in later batches."""
    if type(max_workers) is not int or not 1 <= max_workers <= 16:
        raise ValueError("Invalid worker count")
    if any(not isinstance(k, str) or not k.strip() or not callable(v)
           for k, v in roles.items()):
        raise ValueError("Invalid role")
    results = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(fn): name for name, fn in roles.items()}
        for future in as_completed(futures):
            name = futures[future]
            try:
                results[name] = {"status": "passed", "result": future.result()}
            except Exception as exc:
                results[name] = {"status": "failed", "error_type": type(exc).__name__}
            if on_result is not None:
                on_result(name, results[name])
    return results
