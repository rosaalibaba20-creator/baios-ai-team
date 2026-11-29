"""Revalidate a data-only checkpoint and stage its branch with Core's native token."""
import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from github_missions import CorePublisher, GitHub, GitHubLedger
from scheduled_engine import OWNER, candidate_path, expand_queue, parse_queue, render, validate


def relay(queue, ledger, publisher, core):
    for task in queue:
        mission = task["id"]
        record = ledger.records.get(mission)
        if not record or record["state"] != "generated":
            continue

        base = record["base"]
        if not re.fullmatch(r"[a-f0-9]{40}", base):
            raise ValueError("Invalid Core base")
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", base, "refs/remotes/origin/main"],
            cwd=core, check=True,
        )
        subprocess.run(["git", "checkout", "--detach", base], cwd=core, check=True)
        cases = record["cases"]
        if not validate(cases, task["profile"], core)[0]:
            raise RuntimeError("Saved candidate failed independent Core verification")
        return mission, publisher.prepare(mission, base, candidate_path(mission), render(cases))
    return None, None


def main():
    team = GitHub(f"{OWNER}/baios-ai-team", None, public_read=True)
    core = GitHub(f"{OWNER}/baios-core", os.environ["CORE_TOKEN"])
    ledger = GitHubLedger(team, workflow_sha=None)
    ledger.load()
    queue_file = team.request("contents/state/scheduled-missions.json?ref=main")
    queue = expand_queue(parse_queue(json.loads(base64.b64decode(queue_file["content"]))))
    mission, head = relay(queue, ledger, CorePublisher(core), Path(sys.argv[1]).resolve())
    summary = f"Staged {mission} at {head}" if mission else "No Core candidate awaiting staging"
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
        stream.write(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main()
