"""Read actual Core tracked paths locally; never send source to a provider."""
import json
import subprocess
import sys
from pathlib import Path

def inventory(core):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(core), *args], text=True).strip()
    paths = git("ls-files").splitlines()
    relevant = [p for p in paths if "customer_club" in p.lower() or "customer-club" in p.lower()]
    return {"mission": "CORE-CLUB-001", "status": "inventory_complete",
            "core_sha": git("rev-parse", "HEAD"), "paths": relevant,
            "source_sent_to_provider": False, "implementation_verified": False}

if __name__ == "__main__":
    result = inventory(Path(sys.argv[1]))
    target = Path(sys.argv[2])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2) + "\n")
    print("Core inventory recorded:", len(result["paths"]))
