"""Exact, bounded multi-file patch manifest for reviewed engineering missions."""
import hashlib
import re

PATH = re.compile(r"(?:src/(?:domains/customer_club|application/use_cases)/|tests/tests/)[a-zA-Z0-9_/]+\.py")

def blob_sha(content):
    raw = content.encode("utf-8")
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()

def validate_manifest(changes, allowed_paths):
    if not isinstance(changes, dict) or not 1 <= len(changes) <= 4:
        raise ValueError("Invalid patch size")
    for path, content in changes.items():
        if (not isinstance(path, str) or not PATH.fullmatch(path)
                or path not in allowed_paths or not isinstance(content, str)
                or not content.strip() or len(content.encode("utf-8")) > 32000):
            raise ValueError("Patch outside mission scope")
        compile(content, path, "exec")
    return {path: blob_sha(content) for path, content in changes.items()}

def verify_manifest(commit, base, expected):
    files = commit["files"]
    actual = {f["filename"]: f["sha"] for f in files}
    if ([p["sha"] for p in commit["parents"]] != [base]
            or len(files) != len(expected) or actual != expected
            or any(f["status"] not in {"added", "modified"} for f in files)):
        raise RuntimeError("Candidate differs from validated manifest")
