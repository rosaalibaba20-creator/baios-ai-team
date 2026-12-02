"""Run one authorized Customer Club mission and persist progress across runners."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from autonomous_engine import execute_mission
from github_missions import CorePublisher, EngineeringPublisher, GitHub, GitHubLedger
from engineering_cycle import advance_engineering
from role_batch import run_roles
from durable_roles import advance_roles
from roadmap_queue import load_backlog, select_roadmap, SUPPORTED_ENGINEERING
from sol_adapter import execute_synthetic


OWNER = "rosaalibaba20-creator"
ROLES = {
    "architect": "Cover both 09 and +98 forms of the number.",
    "developer": "Cover representative real-world formatting variants.",
    "tester": "Cover combinations that are easy to overlook.",
    "reviewer": "Cover near-misses that must be rejected.",
}
PROFILES = {
    "outer_whitespace": "Use tabs, newlines, spaces or non-breaking spaces on the outside or inside.",
    "unsupported_unicode": (
        "Use Arabic-Indic digits U+0660-0669, fullwidth digits, a zero-width space "
        "or a zero-width non-joiner. Persian digits U+06F0-06F9 are supported."
    ),
}
PROFILES.update({"length_boundary":"Use too-short or too-long mobile numbers, including local and international forms.","prefix_boundary":"Use incorrect country or mobile prefixes, or missing plus signs.","separator_boundary":"Use hyphens or misplaced plus signs.","persian_mixed":"Use mixed Persian and ASCII digits, without whitespace."})
# Explicit-only profiles require the reviewed queue change and a compatible Core relay.
EXPLICIT_ONLY = frozenset({"bidi_controls", "confusable_plus"})
PROFILES.update({
    "bidi_controls": "Insert one or two direction-control characters (U+061C, U+200E/U+200F, U+202A..U+202E or U+2066..U+2069) in otherwise synthetic 090000000NN or +9890000000NN numbers. Use ASCII digits.",
    "confusable_plus": "Replace the leading ASCII plus with U+FF0B or U+FE62 in synthetic +9890000000NN numbers. Use ASCII digits.",
})
BIDI = re.compile(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
SYNTHETIC_MOBILE = re.compile(r"(?:090000000[0-9]{2}|\+9890000000[0-9]{2})")
COST_POLICY = {
    "live_execution_enabled": True,
    "cost_policy": "owner_authorized_no_per_call_cost_gate",
}
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
ALLOWED_CASE = re.compile(r"[0-9۰-۹٠-٩０-９+\s\u200b\u200c-]*")
SEEDS = {
    "outer_whitespace": ("\t۰۹۰۰۰۰۰۰۰۰۱\n", "\u00a0+989000000001 ", "0900\t0000001"),
    "unsupported_unicode": ("0900000000١", "+98900000000１", "09\u200b000000001", "+۹۸۹۰\u200c۰۰۰۰۰۰۰۱"),
}
SEEDS.update({"length_boundary":["0900000000","090000000000","+9890000000","+9890000000000"],"prefix_boundary":["98900000001","+980900000001","00989000000001","08000000001"],"separator_boundary":["0900-0000001","+98900-0000001","09+000000001","++989000000001"],"persian_mixed":["۰9000000001","+۹۸9000000001","090۰۰۰۰۰۰۰۱"]})
SEEDS.update({
    "bidi_controls": ("09\u200e000000001", "\u061c+989000000002", "09000000003\u2069"),
    "confusable_plus": ("\uff0b989000000001", "\ufe62989000000002", "\uff0b989000000003"),
})


def parse_queue(queue):
    seen = set()
    profiles = set()
    for task in queue:
        mission = task["id"]
        if "recover_legacy" in task and (task["recover_legacy"] is not True
                or mission != "CORE-CLUB-PERSIAN-MIXED" or task["profile"] != "persian_mixed"):
            raise ValueError("Unapproved legacy recovery")
        if (not re.fullmatch(r"CORE-CLUB-[A-Z0-9-]{1,40}", mission)
                or mission in seen or task["profile"] in profiles or task["profile"] not in PROFILES
                or (task["after"] is not None and task["after"] not in seen)):
            raise ValueError("Invalid or out-of-order mission specification")
        seen.add(mission)
        profiles.add(task["profile"])
    return queue


def expand_queue(queue):
    """Derive stable, independent missions from the approved regression catalog."""
    result = list(queue)
    represented = {task["profile"] for task in result}
    for profile in sorted(set(PROFILES) - EXPLICIT_ONLY):
        if profile not in represented:
            result.append({
                "id": "CORE-CLUB-AUTO-" + profile.upper().replace("_", "-"),
                "profile": profile, "after": None,
            })
    return parse_queue(result)


def eligible(raw, profile):
    if profile in EXPLICIT_ONLY:
        if type(raw) is not str or not 1 <= len(raw) <= 32:
            return False
        if profile == "bidi_controls":
            return (1 <= len(BIDI.findall(raw)) <= 2
                    and bool(SYNTHETIC_MOBILE.fullmatch(BIDI.sub("", raw))))
        return bool(re.fullmatch(r"[\uff0b\ufe62]9890000000[0-9]{2}", raw))
    if (type(raw) is not str or not 1 <= len(raw) <= 32 or not ALLOWED_CASE.fullmatch(raw)
            or not any(c.isdecimal() for c in raw)):
        return False
    if profile == "outer_whitespace":
        return any(c.isspace() for c in raw)
    if profile == "length_boundary":
        return bool(re.fullmatch(r"(?:0|\+98)9[0-9]+", raw)) and expected(raw) is None
    if profile == "prefix_boundary":
        return bool(re.fullmatch(r"\+?[0-9]+", raw)) and not re.match(r"(?:09|\+989)", raw)
    if profile == "separator_boundary":
        return "-" in raw or raw.count("+") > 1 or "+" in raw[1:]
    if profile == "persian_mixed":
        return bool(re.search(r"[۰-۹]", raw) and re.search(r"[0-9]", raw)) and not any(c.isspace() for c in raw)
    return bool(re.search(r"[٠-٩０-９\u200b\u200c]", raw))


def invoke_role(task, diagnostic, role, instruction, provider=execute_synthetic):
    profile = task["profile"]
    prompt = (
        "Propose 4 to 8 synthetic Iranian mobile number strings as a plain JSON array. "
        "Use only fictional public test values with local 0900 or international +98900 prefixes, "
        "and malformed variants. Prefer a sequence of at least five zeros and a two-digit suffix. "
        "Return data only, no code or commentary. "
        f"{PROFILES[profile]} Role: {role}. {instruction}\n"
        f"Previous result: {diagnostic or 'none'}."
    )
    return provider(prompt, ledger=None, call_id=f"{task['id']}-{role}",
                    maximum_cents=1, policy=COST_POLICY)


def sanitize_role_output(output, profile):
    # The public ledger receives only short, eligible synthetic fixture strings,
    # never model text, prompts or exception details.
    import unicodedata
    output = output.strip()
    if output.startswith("```json\n") and output.endswith("```"):
        output = output[8:-3].strip()
    try:
        values = json.loads(output)
    except (ValueError, TypeError):
        return []
    if not isinstance(values, list) or not 2 <= len(values) <= 12:
        return []
    def synthetic(raw):
        if not eligible(raw, profile):
            return False
        digits = "".join(str(unicodedata.decimal(ch)) for ch in raw if ch.isdecimal())
        return len(digits) <= 16 and "00000" in digits
    return sorted(set(raw for raw in values if synthetic(raw)))


def generated_cases(task, diagnostic, provider=execute_synthetic):
    profile = task["profile"]

    def invoke(role, instruction):
        return invoke_role(task, diagnostic, role, instruction, provider)

    results = run_roles({
        role: lambda role=role, instruction=instruction: invoke(role, instruction)
        for role, instruction in ROLES.items()
    })
    cases = []
    for result in results.values():
        if result["status"] != "passed":
            raise RuntimeError("SOL role failed; its interrupted request will not be repeated")
        output = result["result"].strip()
        if output.startswith("```json\n") and output.endswith("```"):
            output = output[8:-3].strip()
        try:
            values = json.loads(output)
        except ValueError:
            return []
        if not isinstance(values, list) or not 2 <= len(values) <= 12:
            return []
        accepted = [raw for raw in values if eligible(raw, profile)]
        if not accepted:
            return []
        cases.extend(accepted)
    novel = sorted(set(cases).difference(SEEDS[profile]))
    return [*SEEDS[profile], *novel[:20]] if len(novel) >= 2 else []


def expected(raw):
    value = raw.strip().translate(PERSIAN)
    if re.fullmatch(r"(?:0|\+98)9[0-9]{9}", value):
        return "+98" + value[-10:]
    return None


def render(cases):
    rows = "".join(f"    ({raw!r}, {expected(raw)!r}),\n" for raw in cases)
    return (
        '"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""\n'
        "import unittest\n\n"
        "from domains.customer_club.membership import normalize_mobile\n\n\n"
        "CASES = (\n" + rows + ")\n\n\n"
        "class TestMobileNormalizationBoundary(unittest.TestCase):\n"
        "    def test_mobile_contract(self):\n"
        "        for raw, result in CASES:\n"
        "            with self.subTest(raw=raw):\n"
        "                if result is None:\n"
        "                    with self.assertRaises(ValueError):\n"
        "                        normalize_mobile(raw)\n"
        "                else:\n"
        "                    self.assertEqual(normalize_mobile(raw), result)\n"
    )


def validate(cases, profile, core):
    if (not isinstance(cases, list) or not 5 <= len(cases) <= 24
            or any(not eligible(raw, profile) for raw in cases)):
        return False, "Return eligible cases including at least two distinct variants"
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test_candidate.py"
        path.write_text(render(cases), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", directory],
            cwd=core, env={"PYTHONPATH": str(core / "src"), "PYTHONUTF8": "1"},
            capture_output=True, timeout=45,
        )
    return (True, "") if result.returncode == 0 else (False, "Cases did not match the defined mobile contract")


def candidate_path(mission):
    return f"tests/tests/test_baios_{mission.lower().replace('-', '_')}.py"


def advance(queue, ledger, publisher, owner, core, base,
            generate=generated_cases, verify=validate, *, durable=False, provider=execute_synthetic):
    completed = None
    waiting = None
    for task in queue:
        mission, profile = task["id"], task["profile"]
        record = ledger.records.get(mission, {})
        state = record.get("state")
        if state in {"awaiting_ci", "ci_failed"}:
            status, url = publisher.observe_ci(record)
            updated = {**record, "state": status, "ci": url}
            if updated != record:
                ledger.save(mission, updated)
            if status == "awaiting_ci":
                waiting = waiting or (mission, status, record["url"])
                continue
            if updated != record:
                if status != "passed":
                    waiting = waiting or (mission, status, url or record["url"])
                    continue
                completed = mission, status, url or record["url"]
            continue
        if durable and (not state or state in {"generating", "retry_roles"}
                        or (state == "interrupted" and task.get("recover_legacy") is True
                            and "roles" not in record and not record.get("legacy_recovered"))):
            after = task["after"]
            if after and ledger.records.get(after, {}).get("state") != "passed":
                continue
            if state == "generating" and not ledger.previous_finished(*record["owner"]):
                return mission, "busy", None
            if state == "generating" and "roles" not in record:
                ledger.save(mission, {**record, "state": "interrupted"})
                return mission, "interrupted", None
            result = advance_roles(task, ledger, owner, base, ROLES,
                lambda role: invoke_role(task, "", role, ROLES[role], provider),
                lambda output: sanitize_role_output(output, profile),
                lambda cases: verify(cases, profile, core)[0], SEEDS[profile])
            if result == "generated":
                return advance([task], ledger, publisher, owner, core, base, generate, verify,
                               durable=True, provider=provider)
            return mission, result, None
        if state == "generating":
            if not ledger.previous_finished(*record["owner"]):
                return mission, "busy", None
            ledger.save(mission, {**record, "state": "interrupted"})
            return mission, "interrupted", None
        if state == "generated":
            cases = record["cases"]
            # Keep the tested base even if main advances between a write and its acknowledgement.
            proposal = publisher.publish(mission, record["base"], candidate_path(mission), render(cases))
            if proposal is None:
                return mission, "awaiting_core_branch", None
            ledger.save(mission, {**record, **proposal, "state": "awaiting_ci"})
            return mission, "awaiting_ci", proposal["url"]
        if state:
            continue
        after = task["after"]
        if after and ledger.records.get(after, {}).get("state") != "passed":
            continue
        started = {"state": "generating", "owner": owner, "base": base}
        ledger.save(mission, started)

        def checkpoint(cases):
            ledger.save(mission, {**started, "state": "generated", "cases": cases})
            return mission

        outcome = execute_mission(
            lambda feedback: generate(task, feedback),
            lambda cases: verify(cases, profile, core),
            checkpoint,
            lambda _outcome: None,
            max_attempts=2,
        )
        if outcome.status == "blocked":
            ledger.save(mission, {**started, "state": "validation_failed"})
            return mission, "validation_failed", None
        # The durable checkpoint is written before making any Core write.
        return advance([task], ledger, publisher, owner, core, base, generate, verify)
    return waiting or completed or (None, "idle", None)


def reconcile_ci(mission, ledger, publisher, *, attempts=9, interval=15, sleep=time.sleep):
    """Observe an existing PR without generating, publishing or rerunning anything.

    Poll at most nine times (two minutes of sleep by default). A pending CI
    remains resumable by the next scheduled cycle; only exact-head evidence
    from CorePublisher.observe_ci can mark it passed.
    """
    if attempts < 1 or interval < 0:
        raise ValueError("Invalid CI polling bounds")
    record = ledger.records[mission]
    if record["state"] != "awaiting_ci":
        raise ValueError("CI reconciliation requires a pending mission")
    for index in range(attempts):
        status, url = publisher.observe_ci(record)
        updated = {**record, "state": status, "ci": url}
        if updated != record:
            ledger.save(mission, updated)
            record = updated
        if status != "awaiting_ci":
            return mission, status, url or record["url"]
        if index + 1 < attempts:
            sleep(interval)
    return mission, "awaiting_ci", record.get("ci") or record["url"]


def main():
    core = Path(sys.argv[1]).resolve()
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=core, text=True).strip()
    team_api = GitHub(f"{OWNER}/baios-ai-team", os.environ.get("TEAM_TOKEN"))
    core_api = GitHub(f"{OWNER}/baios-core", os.environ.get("BAIOS_CORE_PR_TOKEN"))
    core_api.request("pulls?per_page=1")
    ledger = GitHubLedger(team_api, os.environ["GITHUB_SHA"])
    ledger.load()
    owner = [int(os.environ["GITHUB_RUN_ID"]), int(os.environ["GITHUB_RUN_ATTEMPT"])]
    queue_path = Path(__file__).resolve().parents[1] / "state/scheduled-missions.json"
    queue = expand_queue(parse_queue(json.loads(queue_path.read_text(encoding="utf-8"))))
    publisher = CorePublisher(core_api)
    mission, state, url = advance(queue, ledger, publisher, owner, core, base, durable=True)
    if state == "awaiting_ci":
        mission, state, url = reconcile_ci(mission, ledger, publisher)
    summary = f"{mission or 'Queue'}: {state}" + (f" · {url}" if url else "")
    if state == "idle":
        backlog = load_backlog()
        image = os.environ.get("BAIOS_ENGINEERING_IMAGE")
        next_task = select_roadmap(backlog, ledger.records, SUPPORTED_ENGINEERING)
        unsupported = sum(t.get("gate") == "engineering" and t.get("execution") == "enabled"
                          and t.get("id") not in SUPPORTED_ENGINEERING for t in backlog["missions"])
        from consent_live_probe import MISSION as CONSENT_PROBE, advance_consent_probe
        if image and CONSENT_PROBE not in ledger.records and ledger.records.get("club-report-summary", {}).get("state") == "passed":
            state = advance_consent_probe(ledger, owner, core, base, image, execute_synthetic)
            summary += f" · {CONSENT_PROBE}: {state}"
        elif image and next_task:
            state = advance_engineering(next_task, ledger, EngineeringPublisher(core_api),
                                        owner, core, base, image)
            summary += f" · {next_task['id']}: {state}"
        elif image:
            from shared_kernel_cycle import MISSION as SHARED_ACCEPTANCE, advance_shared_kernel
            if SHARED_ACCEPTANCE not in ledger.records:
                state = advance_shared_kernel(ledger, owner, core, base, image)
                summary += f" · {SHARED_ACCEPTANCE}: {state}"
        elif image and ledger.records.get(CONSENT_PROBE, {}).get("state") == "passed":
            from durable_shared_validation import MISSION as SHARED_VALIDATION, advance_shared_validation
            if SHARED_VALIDATION not in ledger.records:
                state = advance_shared_validation(ledger, owner, core, base, image)
                summary += f" · {SHARED_VALIDATION}: {state}"
            else:
                recorded = ledger.records[SHARED_VALIDATION].get("state")
                # A retained failed or interrupted checkpoint must not look like a successful idle cycle.
                state = "offline_passed" if recorded == "offline_passed" else (
                    "offline_failed" if recorded == "offline_failed" else "offline_interrupted")
                summary += f" · {SHARED_VALIDATION}: {state}"
        planned = sum(m["status"] == "planned" for m in backlog["missions"])
        summary += f" · roadmap planned={planned}; executable={bool(next_task and image)}; unsupported_enabled={unsupported}"
        from roadmap_readiness import readiness_counts
        summary += " · readiness=" + json.dumps(readiness_counts(backlog, ledger.records, SUPPORTED_ENGINEERING), sort_keys=True)
    print(summary)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
        stream.write(summary + "\n")
    return int(state in {"interrupted", "validation_failed", "quarantined", "ci_failed", "head_changed", "retry_roles", "role_failed", "preflight_failed", "offline_failed"})


if __name__ == "__main__":
    sys.exit(main())
