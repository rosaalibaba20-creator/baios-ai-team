"""GitHub-backed mission checkpoints and exact-head Core publication."""
import base64
import hashlib
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class GitHubError(RuntimeError):
    def __init__(self, operation, status):
        self.status = status
        super().__init__(f"{operation} returned HTTP {status}")


class GitHub:
    def __init__(self, repository, token, *, public_read=False):
        if not token and not public_read:
            raise ValueError(f"GitHub credential unavailable for {repository}")
        self.prefix = f"https://api.github.com/repos/{repository}/"
        self.repository = repository
        self.token = token

    def request(self, path, *, method="GET", data=None, missing=False):
        if not self.token and method != "GET":
            raise ValueError("A public reader cannot write to GitHub")
        headers = {
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = Request(
            self.prefix + path,
            data=json.dumps(data).encode() if data is not None else None,
            method=method,
            headers=headers,
        )
        try:
            with urlopen(request, timeout=20) as response:
                return json.load(response)
        except HTTPError as exc:
            if missing and exc.code == 404:
                return None
            raise GitHubError(method + " " + path.split("?")[0], exc.code) from None


class GitHubLedger:
    BRANCH = "baios-agent-state"
    PATH = "state/runtime-missions.json"

    def __init__(self, api, workflow_sha):
        self.api = api
        self.workflow_sha = workflow_sha
        self.blob_sha = None
        self.records = {}

    def load(self):
        branch = self.api.request(f"git/ref/heads/{self.BRANCH}", missing=True)
        if branch is None:
            return
        result = self.api.request(
            f"contents/{self.PATH}?ref={branch['object']['sha']}", missing=True
        )
        if result is not None:
            self.blob_sha = result["sha"]
            self.records = json.loads(base64.b64decode(result["content"]))

    def save(self, mission, record):
        if self.blob_sha is None:
            branch_path = f"git/ref/heads/{self.BRANCH}"
            if self.api.request(branch_path, missing=True) is None:
                self.api.request("git/refs", method="POST", data={
                    "ref": f"refs/heads/{self.BRANCH}", "sha": self.workflow_sha,
                })
        updated = {**self.records, mission: record}
        content = base64.b64encode(json.dumps(updated, sort_keys=True).encode()).decode()
        data = {"message": f"Record {mission} {record['state']}", "branch": self.BRANCH, "content": content}
        if self.blob_sha is not None:
            data["sha"] = self.blob_sha
        result = self.api.request(f"contents/{self.PATH}", method="PUT", data=data)
        self.blob_sha = result["content"]["sha"]
        self.records = updated

    def previous_finished(self, run_id, attempt):
        run = self.api.request(f"actions/runs/{run_id}/attempts/{attempt}")
        return run["status"] == "completed"


class CorePublisher:
    WORKFLOW = ".github/workflows/tests.yml"
    JOBS = {"Memory tests", "PostgreSQL integration tests"}

    def __init__(self, api):
        self.api = api

    def prepare(self, mission, base, path, content):
        branch = f"agent/auto-{mission.lower()}"
        ref = f"git/ref/heads/{branch}"
        existing = self.api.request(ref, missing=True)
        if existing is None:
            base_commit = self.api.request(f"git/commits/{base}")
            tree = self.api.request("git/trees", method="POST", data={
                "base_tree": base_commit["tree"]["sha"],
                "tree": [{"path": path, "mode": "100644", "type": "blob", "content": content}],
            })
            commit = self.api.request("git/commits", method="POST", data={
                "message": f"Add Customer Club regression coverage ({mission})",
                "tree": tree["sha"],
                "parents": [base],
            })
            existing = self.api.request("git/refs", method="POST", data={
                "ref": f"refs/heads/{branch}", "sha": commit["sha"],
            })
        head = existing["object"]["sha"]
        self.verify_candidate(head, base, path, content)
        return head

    def publish(self, mission, base, path, content):
        branch = f"agent/auto-{mission.lower()}"
        existing = self.api.request(f"git/ref/heads/{branch}", missing=True)
        if existing is None:
            return None
        head = existing["object"]["sha"]
        self.verify_candidate(head, base, path, content)
        query = urlencode({"state": "all", "head": f"{self.api.repository.split('/')[0]}:{branch}", "base": "main"})
        pulls = self.api.request(f"pulls?{query}")
        if len(pulls) > 1:
            raise RuntimeError("Multiple pull requests for the same mission")
        if pulls:
            pull = pulls[0]
        else:
            pull = self.api.request("pulls", method="POST", data={
                "title": f"Customer Club regression coverage ({mission})",
                "body": (
                    f"Test-only mission {mission}. The fixed test renderer and the generated "
                    f"synthetic cases were validated against Core base {base}.\n\n"
                    f"Candidate head: {head}. Core CI and human review gate the merge."
                ),
                "head": branch, "base": "main", "draft": True,
            })
        if pull["head"]["sha"] != head:
            raise RuntimeError("Candidate changed during publication")
        return {"head": head, "branch": branch, "pr": pull["number"], "url": pull["html_url"]}

    def verify_candidate(self, head, base, path, content):
        commit = self.api.request(f"commits/{head}?per_page=2")
        encoded = content.encode()
        blob = hashlib.sha1(f"blob {len(encoded)}\0".encode() + encoded).hexdigest()
        files = commit["files"]
        if ([p["sha"] for p in commit["parents"]] != [base] or len(files) != 1
                or files[0]["filename"] != path or files[0]["status"] != "added"
                or files[0]["sha"] != blob):
            raise RuntimeError("Existing branch differs from the validated candidate")

    def observe_ci(self, record):
        pull = self.api.request(f"pulls/{record['pr']}")
        if pull["head"]["sha"] != record["head"]:
            return "head_changed", None
        query = urlencode({"head_sha": record["head"], "event": "pull_request", "per_page": 30})
        response = self.api.request(f"actions/runs?{query}")
        runs = [
            run for run in response["workflow_runs"]
            if run["path"] == self.WORKFLOW and run["head_branch"] == record["branch"]
            and run["head_sha"] == record["head"]
            and any(pr["number"] == record["pr"] for pr in run["pull_requests"])
        ]
        if not runs:
            return ("closed" if pull["state"] == "closed" else "awaiting_ci"), None
        run = max(runs, key=lambda item: (item["run_number"], item["run_attempt"]))
        if run["status"] != "completed":
            return "awaiting_ci", run["html_url"]
        if run["conclusion"] != "success":
            return "ci_failed", run["html_url"]
        jobs = self.api.request(f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs")["jobs"]
        if not self.JOBS.issubset({job["name"] for job in jobs if job["conclusion"] == "success"}):
            return "ci_failed", run["html_url"]
        return "passed", run["html_url"]


class EngineeringPublisher(CorePublisher):
    """Publish only a previously validated, explicitly scoped manifest."""
    def preflight_write(self, base):
        """Test the runtime token's Git-tree write capability without changing refs.

        Recreate an identical tree using one existing, pinned blob. This does
        not prove permission to create commits, refs or pull requests.
        """
        parent = self.api.request("git/commits/" + base)
        path = "src/domains/customer_club/report.py"
        blob = self.api.request("contents/" + path + "?ref=" + base)
        if blob.get("type") != "file" or blob.get("path") != path:
            raise RuntimeError("Preflight blob mismatch")
        tree = self.api.request("git/trees", method="POST", data={
            "base_tree": parent["tree"]["sha"],
            "tree": [{"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]}],
        })
        if tree.get("sha") != parent["tree"]["sha"]:
            raise RuntimeError("Preflight changed tree")

    def prepare_manifest(self, mission, base, changes, allowed_paths):
        from patch_manifest import validate_manifest, verify_manifest
        import re
        if not re.fullmatch(r"(?:ROADMAP-[A-Z0-9-]{1,40}|[a-z][a-z0-9-]{1,40})", mission):
            raise ValueError("Invalid engineering mission ID")
        expected = validate_manifest(changes, allowed_paths)
        branch = "agent/auto-roadmap-" + mission.lower().removeprefix("roadmap-")
        ref = self.api.request("git/ref/heads/" + branch, missing=True)
        if ref is None:
            parent = self.api.request("git/commits/" + base)
            tree = self.api.request("git/trees", method="POST", data={
                "base_tree": parent["tree"]["sha"],
                "tree": [{"path": p, "mode": "100644", "type": "blob", "content": c}
                         for p, c in sorted(changes.items())],
            })
            commit = self.api.request("git/commits", method="POST", data={
                "message": "Engineering candidate " + mission,
                "tree": tree["sha"], "parents": [base],
            })
            ref = self.api.request("git/refs", method="POST", data={
                "ref": "refs/heads/" + branch, "sha": commit["sha"],
            })
        head = ref["object"]["sha"]
        verify_manifest(self.api.request("commits/" + head), base, expected)
        return head

    def publish_manifest(self, mission, base, changes, allowed_paths):
        from patch_manifest import validate_manifest, verify_manifest
        import re
        if not re.fullmatch(r"(?:ROADMAP-[A-Z0-9-]{1,40}|[a-z][a-z0-9-]{1,40})", mission):
            raise ValueError("Invalid engineering mission ID")
        expected = validate_manifest(changes, allowed_paths)
        branch = "agent/auto-roadmap-" + mission.lower().removeprefix("roadmap-")
        ref = self.api.request("git/ref/heads/" + branch, missing=True)
        if ref is None:
            return None
        head = ref["object"]["sha"]
        verify_manifest(self.api.request("commits/" + head), base, expected)
        query = urlencode({"state": "all", "head": self.api.repository.split("/")[0] + ":" + branch, "base": "main"})
        pulls = self.api.request("pulls?" + query)
        if len(pulls) > 1:
            raise RuntimeError("Duplicate engineering pull requests")
        pull = pulls[0] if pulls else self.api.request("pulls", method="POST", data={
            "title": "Engineering candidate " + mission,
            "body": "Scoped candidate; exact-head CI and independent review required.",
            "head": branch, "base": "main", "draft": True,
        })
        if pull["head"]["sha"] != head:
            raise RuntimeError("Engineering candidate head changed")
        return {"head": head, "branch": branch, "pr": pull["number"], "url": pull["html_url"]}
