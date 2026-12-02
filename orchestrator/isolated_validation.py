"""Validate untrusted proposals in a disposable, network-disabled container."""
import shutil
import re
import subprocess
import tempfile
from pathlib import Path
from patch_manifest import validate_manifest

def validate_isolated(core, changes, allowed_paths, image, runner=subprocess.run):
    validate_manifest(changes, allowed_paths)
    if set(changes) != set(allowed_paths):
        raise ValueError("All mission files must be supplied")
    if not re.fullmatch(r"python@sha256:[0-9a-f]{64}", image):
        raise ValueError("A pinned Python image is required")
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp) / "core"
        for root in (core / "src", core / "tests"):
            if root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
                raise ValueError("Symlinks are not allowed in validation inputs")
        shutil.copytree(core / "src", workspace / "src", symlinks=False)
        shutil.copytree(core / "tests", workspace / "tests", symlinks=False)
        for path, content in changes.items():
            target = workspace / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        result = runner(["docker", "run", "--rm", "--pull=never", "--network=none",
                         "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                         "--user=65534:65534", "--pids-limit=64", "--memory=512m", "--cpus=1",
                         "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
                         "-v", f"{workspace}:/work:ro", "-w", "/work",
                         "-e", "PYTHONPATH=/work/src", "-e", "PYTHONDONTWRITEBYTECODE=1",
                         image, "python", "-m", "unittest", "discover", "-s", "tests/tests",
                         "-p", "test_baios_engineering_*.py"],
                        capture_output=True, timeout=120)
        if result.returncode != 0 or b"Ran 0 tests" in result.stderr:
            return False, "Isolated validation failed"
        if "src/domains/customer_club/report_summary.py" in changes:
            # Fixed acceptance cases maintained outside the generated manifest.
            harness = """from domains.customer_club.report_summary import summarize_counts
assert summarize_counts(0, 0) == {"new_members": 0, "returning_members": 0}
assert summarize_counts(7, 3) == {"new_members": 7, "returning_members": 3}
for a, b in [(-1, 0), (0, -1), (True, 0), (0, False), (1.5, 0), (0, "2"), (None, 0)]:
    try:
        summarize_counts(a, b)
    except ValueError:
        continue
    raise AssertionError("Invalid counts accepted")
print("BAIOS_ACCEPTANCE_COMPLETED")
"""
            command = ["docker", "run", "--rm", "--pull=never", "--network=none",
                       "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                       "--user=65534:65534", "--pids-limit=64", "--memory=512m", "--cpus=1",
                       "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
                       "-v", f"{workspace}:/work:ro", "-w", "/work",
                       "-e", "PYTHONPATH=/work/src", "-e", "PYTHONDONTWRITEBYTECODE=1",
                       image, "python", "-c", harness]
            checked = runner(command, capture_output=True, timeout=120)
            if checked.returncode != 0 or b"BAIOS_ACCEPTANCE_COMPLETED" not in checked.stdout:
                return False, "Independent acceptance failed"
        elif "src/domains/customer_club/returning_delta.py" in changes:
            from four_role_delta_contract import manifest, PATHS
            if changes != manifest() or set(allowed_paths) != set(PATHS):
                return False, "Unreviewed returning delta manifest"
            harness = """from domains.customer_club.returning_delta import returning_delta
for a, b in [(0,0), (9,4), (3,10), (10**30,1), (1,10**30)]:
    assert returning_delta(a,b) == a-b
for a,b in [(True,0),(0,False),(-1,0),(0,-1),(1.0,0),(0,'1'),(None,0)]:
    try:
        returning_delta(a,b)
    except ValueError:
        continue
    raise AssertionError("Invalid count accepted")
print("BAIOS_DELTA_ACCEPTANCE_COMPLETED")
"""
            command = ["docker", "run", "--rm", "--pull=never", "--network=none",
                       "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                       "--user=65534:65534", "--pids-limit=64", "--memory=512m", "--cpus=1",
                       "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
                       "-v", f"{workspace}:/work:ro", "-w", "/work",
                       "-e", "PYTHONPATH=/work/src", "-e", "PYTHONDONTWRITEBYTECODE=1",
                       image, "python", "-c", harness]
            checked = runner(command, capture_output=True, timeout=120)
            if checked.returncode != 0 or b"BAIOS_DELTA_ACCEPTANCE_COMPLETED" not in checked.stdout:
                return False, "Independent acceptance failed"
        elif any(path.startswith("src/") for path in changes):
            return False, "No independent acceptance harness for source mission"
        return True, ""
