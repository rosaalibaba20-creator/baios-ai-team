"""Independent read-only schedule monitor; optional explicitly enabled fallback."""
import argparse
import fcntl
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

TARGETS = {
    "team": ("rosaalibaba20-creator/baios-ai-team", "autonomous-engine.yml"),
    "core": ("rosaalibaba20-creator/baios-core", "baios-agent-staging.yml"),
}
GAP = 45 * 60
COOLDOWN = 45 * 60

def request(path, token=None, payload=None):
    headers = {"Accept":"application/vnd.github+json", "User-Agent":"BAIOS-watchdog",
               "X-GitHub-Api-Version":"2022-11-28"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    with urlopen(Request("https://api.github.com/repos/" + path, data=data, headers=headers), timeout=20) as response:
        raw = response.read()
        return json.loads(raw) if raw else None

def epoch(value):
    return datetime.fromisoformat(value.replace("Z","+00:00")).timestamp()

def assess(runs, now, previous_dispatch=0):
    native = sorted((r for r in runs if r["event"] == "schedule"),
                    key=lambda r: epoch(r["created_at"]), reverse=True)
    latest = native[0] if native else None
    age = now - epoch(latest["created_at"]) if latest else None
    stale = age is None or age > GAP
    active = any(r["status"] != "completed" for r in runs)
    recent = any(r["event"] in {"schedule","workflow_dispatch","push"} and
                 now - epoch(r["created_at"]) < COOLDOWN for r in runs)
    if stale:
        health = "stale"
    elif latest["run_attempt"] != 1:
        health = "rerun_requires_audit"
    elif latest["status"] != "completed":
        health = "pending"
    elif latest["conclusion"] != "success":
        health = "failed"
    else:
        health = "healthy"
    return {"health": health, "native_run_id": latest["id"] if latest else None,
            "native_attempt": latest["run_attempt"] if latest else None,
            "native_conclusion": latest["conclusion"] if latest else None,
            "native_age_seconds": int(age) if age is not None else None,
            "native_stale": stale, "active_run": active,
            "fallback_eligible": stale and not active and not recent
                and now - previous_dispatch >= COOLDOWN}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dispatch", action="store_true", help="Explicit fallback; never native acceptance")
    parser.add_argument("--state", default="/var/lib/baios-watchdog/dispatch.json")
    args = parser.parse_args()
    token = os.environ.get("BAIOS_WATCHDOG_TOKEN")
    if args.dispatch and not token:
        parser.error("Fallback requires an Actions write token")
    path = Path(args.state)
    path.parent.mkdir(parents=True, exist_ok=True)
    unhealthy = False
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = json.loads(path.read_text()) if path.exists() else {}
        for key, (repo, workflow) in TARGETS.items():
            prefix = repo + "/actions/workflows/" + workflow
            try:
                runs = request(prefix + "/runs?branch=main&per_page=100", token)["workflow_runs"]
                result = assess(runs, time.time(), state.get(key,0))
                unhealthy = unhealthy or result["health"] not in {"healthy", "pending"}
                result["target"] = key
                result["observed_at"] = datetime.now(timezone.utc).isoformat()
                result["fallback_sent"] = False
                if args.dispatch and result["fallback_eligible"]:
                    # Reserve cooldown before network call; ambiguous failures never immediately retry.
                    state[key] = time.time()
                    temp = path.with_suffix(".tmp")
                    temp.write_text(json.dumps(state))
                    os.chmod(temp, 0o600)
                    temp.replace(path)
                    request(prefix + "/dispatches", token, {"ref":"main"})
                    result["fallback_sent"] = True
                print(json.dumps(result), flush=True)
            except Exception as exc:
                # Never log tokens, headers, response bodies or exception text.
                unhealthy = True
                print(json.dumps({"target":key,"observation":"unknown","health":"unknown",
                                  "error_type":type(exc).__name__}), flush=True)
                continue
    return 2 if unhealthy else 0

if __name__ == "__main__":
    raise SystemExit(main())
