"""Revalidate a data-only checkpoint and stage its branch with Core's native token."""
import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from github_missions import CorePublisher, EngineeringPublisher, GitHub, GitHubLedger
from publication_review import reviewed_manifest
from isolated_validation import validate_isolated
from roadmap_queue import load_backlog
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


def relay_engineering(backlog, ledger, publisher, core, image):
    for task in backlog["missions"]:
        if task.get("gate") != "engineering" or task.get("execution") != "enabled":
            continue
        mission = task["id"]
        record = ledger.records.get(mission, {})
        if record.get("state") != "generated":
            continue
        if reviewed_manifest(record["changes"]) != record["changes"]:
            continue
        base = record["base"]
        if not re.fullmatch(r"[a-f0-9]{40}", base):
            raise ValueError("Invalid Core base")
        subprocess.run(["git", "merge-base", "--is-ancestor", base, "refs/remotes/origin/main"], cwd=core, check=True)
        subprocess.run(["git", "checkout", "--detach", base], cwd=core, check=True)
        paths = set(task["allowed_paths"])
        changes = record["changes"]
        if not validate_isolated(core, changes, paths, image)[0]:
            raise RuntimeError("Independent engineering validation failed")
        return mission, publisher.prepare_manifest(mission, base, changes, paths)
    return None, None


def main():
    token = os.environ.get("BAIOS_TEAM_READ_TOKEN") or os.environ["CORE_TOKEN"]
    team = GitHub(f"{OWNER}/baios-ai-team", token)
    core = GitHub(f"{OWNER}/baios-core", os.environ["CORE_TOKEN"])
    ledger = GitHubLedger(team, workflow_sha=None)
    ledger.load()
    queue_file = team.request("contents/state/scheduled-missions.json?ref=main")
    queue = expand_queue(parse_queue(json.loads(base64.b64decode(queue_file["content"]))))
    mission, head = relay(queue, ledger, CorePublisher(core), Path(sys.argv[1]).resolve())
    if not mission and os.environ.get("BAIOS_ENGINEERING_IMAGE"):
        mission, head = relay_engineering(load_backlog(), ledger, EngineeringPublisher(core),
                                          Path(sys.argv[1]).resolve(), os.environ["BAIOS_ENGINEERING_IMAGE"])
    summary = f"Staged {mission} at {head}" if mission else "No Core candidate awaiting staging"
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
        stream.write(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main()
