const OWNER = "rosaalibaba20-creator";
const VERSION = "5.1.2";

const TARGETS = [
{
repo: "baios-ai-team",
workflow: "autonomous-engine.yml",
sha: "__TEAM_RELEASE_SHA__",
job: "cycle"
},
{
repo: "baios-core",
workflow: "baios-agent-staging.yml",
sha: "82e17e0881ef7a1d8114281f4f8babe7a77a6574",
job: "stage"
}
];

const now = () => Math.floor(Date.now() / 1000);
const epoch = value =>
Math.floor(Date.parse(value) / 1000);

async function github(env, path, method = "GET", body) {
if (!env.GITHUB_TOKEN) {
throw new Error("TOKEN_MISSING");
}

const response = await fetch(
`https://api.github.com${path}`,
{
method,
redirect: "manual",
headers: {
"User-Agent": "BAIOS-Cloud-Watchdog",
"Accept": "application/vnd.github+json",
"X-GitHub-Api-Version": "2022-11-28",
"Authorization": `Bearer ${env.GITHUB_TOKEN}`,
"Content-Type": "application/json"
},
body: body ? JSON.stringify(body) : undefined
}
);

if (!response.ok) {
throw new Error(`GitHub HTTP ${response.status}`);
}

if (method === "POST") {
return { accepted: true, http: response.status };
}

return response.json();
}

async function config(env) {
const data = await env.DB.prepare(
"SELECT * FROM watchdog_config"
).all();

const c = Object.fromEntries(
data.results.map(r => [r.config_key, r.config_value])
);

const valid =
["acceptance", "continuity"].includes(c.mode) &&
["true", "false"].includes(c.recovery_enabled) &&
c.stale_minutes === "45" &&
c.cooldown_minutes === "45" &&
c.max_dispatches_per_repo_24h === "32" &&
c.halt_on_uncertain === "true";

return {
valid,
mode: c.mode || "acceptance",
enabled: valid &&
c.mode === "continuity" &&
c.recovery_enabled === "true",
stale: 2700,
cooldown: 2700,
maximum: 32
};
}

async function saveRun(env, t, r) {
// Preserve historical attempt 1; reruns are never substitute evidence.
if (r.run_attempt !== 1) return;
await env.DB.prepare(`
INSERT INTO watchdog_history (
repo, workflow, event_type, status,
run_id, head_sha, dispatch_at,
completed_at, details, created_at
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(repo, run_id)
WHERE run_id IS NOT NULL
DO UPDATE SET
status = excluded.status,
completed_at = excluded.completed_at,
details = excluded.details
WHERE watchdog_history.completed_at IS NULL AND watchdog_history.head_sha = excluded.head_sha
`).bind(
t.repo, t.workflow, r.event,
r.conclusion || r.status,
String(r.id), r.head_sha,
epoch(r.created_at),
r.status === "completed"
? epoch(r.updated_at) : null,
JSON.stringify({
attempt: r.run_attempt,
url: r.html_url
}),
now()
).run();
}

async function audit(env, t, status, details) {
await env.DB.prepare(`
INSERT INTO watchdog_history (
repo, workflow, event_type,
status, details, created_at
)
VALUES (?, ?, 'recovery_request', ?, ?, ?)
`).bind(
t.repo, t.workflow, status,
JSON.stringify(details), now()
).run();
}

async function setState(env, t, status, runId, prior, stamp) {
const result=await env.DB.prepare(`
UPDATE watchdog_state
SET status = ?, last_run_id = ?, updated_at = ?
WHERE repo = ? AND status = ? AND last_dispatch_at = ?
`).bind(status,runId,now(),t.repo,prior,stamp).run();
if (result.meta.changes !== 1) throw new Error("STATE_CAS_CONFLICT");
}

// Continuity only. A push or dispatch is never native acceptance evidence.
export function operationalRun(run, jobs, target) {
return Boolean(run && Number.isSafeInteger(run.id) && run.id > 0 &&
/^[a-f0-9]{40}$/.test(target.sha) &&
run.head_sha === target.sha && run.head_branch === "main" &&
run.path === ".github/workflows/" + target.workflow &&
run.run_attempt === 1 && run.status === "completed" && run.conclusion === "success" &&
["schedule","push","workflow_dispatch"].includes(run.event) &&
Array.isArray(jobs) &&
jobs.filter(j=>j.name===target.job).length===1 &&
jobs.some(j=>j.name===target.job && j.status==="completed" && j.conclusion==="success" &&
j.run_id===run.id && j.run_attempt===1));
}
export function dispatchMatches(runs,state,target) {
return runs.filter(r=>r.event==="workflow_dispatch" && r.head_branch==="main" &&
r.path===".github/workflows/"+target.workflow && r.head_sha===target.sha &&
r.run_attempt===1 && epoch(r.created_at)>=state.last_dispatch_at-10 &&
epoch(r.created_at)<=state.last_dispatch_at+300);
}

// Report current cadence independently of history. When in doubt, do not re-arm.
export function observeNative(runs, target, currentTime, staleSeconds) {
const relevant = (runs ?? []).filter(r =>
Number.isSafeInteger(r.id) && r.id > 0 &&
r.event === "schedule" && r.head_branch === "main" &&
r.path === ".github/workflows/" + target.workflow);
const historical = relevant.find(r => r.head_sha !== target.sha) ?? null;
const run = relevant.find(r => r.head_sha === target.sha) ?? null;
if (!run) return {run, historical, age: null, status: historical ? "NO_CURRENT_SCHEDULE" : "NO_SCHEDULE"};
if (run.run_attempt !== 1) return {run, historical, age: null, status: "NATIVE_AUDIT_REQUIRED"};
const stamp = epoch(run.created_at);
if (!Number.isFinite(stamp) || stamp > currentTime) {
return {run, historical, age: null, status: "NATIVE_TIMESTAMP_INVALID"};
}
const age = currentTime - stamp;
return {run, historical, age, status: age >= staleSeconds ? "STALE" : "RECENT"};
}

export async function inspect(env, t, c) {
const base = `/repos/${OWNER}/${t.repo}`;
const wf = `${base}/actions/workflows/${t.workflow}`;

try {
const branch = await github(
env, `${base}/branches/main`
);

const native = await github(
env, `${wf}/runs?event=schedule&branch=main&per_page=5`
);

const fallback = await github(
env, `${wf}/runs?event=workflow_dispatch&branch=main&per_page=5`
);
const pinnedNative = /^[a-f0-9]{40}$/.test(t.sha) && branch.commit.sha === t.sha
? await github(env, `${wf}/runs?event=schedule&branch=main&head_sha=${t.sha}&per_page=1`)
: null;

const nativeRuns = [
...(pinnedNative?.workflow_runs || []), ...(native.workflow_runs || [])
];
const {run: nr, historical, age, status: nativeStatus} = observeNative(nativeRuns, t, now(), c.stale);
const fr = fallback.workflow_runs?.[0];

const seen = new Set();
for (const r of [...nativeRuns, ...(fallback.workflow_runs || [])]) {
const key = `${r.id}:${r.run_attempt}`;
if (seen.has(key)) continue;
seen.add(key);
await saveRun(env, t, r);
}

const report = {
repo: t.repo,
sha_match: branch.commit.sha === t.sha,
native_run_id: nr?.id || null,
native_attempt: nr?.run_attempt || null,
native_result: nr?.conclusion || null,
minutes_since_schedule:
age === null ? null : Math.floor(age / 60),
native_status: nativeStatus,
historical_native_run_id: historical?.id ?? null,
historical_native_head: historical?.head_sha ?? null,
fallback_run_id: fr?.id || null,
fallback_result: fr?.conclusion || null,
fallback_acceptance_eligible: false
};

let state = await env.DB.prepare(
"SELECT * FROM watchdog_state WHERE repo = ?"
).bind(t.repo).first();

if (fr) {
const jobs = await github(
env,
`${base}/actions/runs/${fr.id}/jobs?per_page=100`
);

report.fallback_jobs = jobs.jobs.map(j => ({
name: j.name,
conclusion: j.conclusion
}));

report.operational_success = operationalRun(fr,jobs.jobs,t);
}

if (!c.enabled) {
return {
...report,
recovery: "READ_ONLY",
saved_state: state?.status || null
};
}

if (!report.sha_match || !nr || !/^[a-f0-9]{40}$/.test(t.sha)) {
return { ...report, recovery: "SHA_OR_BASELINE_BLOCK" };
}

if (state && [
"dispatch_pending",
"dispatch_uncertain"
].includes(state.status)) {
return { ...report, recovery: "MANUAL_AUDIT_REQUIRED" };
}

if (state?.status === "dispatch_accepted") {
const matches = dispatchMatches(fallback.workflow_runs || [],state,t);

if (matches.length !== 1 ||
matches[0].id !== fr?.id ||
!report.operational_success) {
return {
...report,
recovery: "PREVIOUS_DISPATCH_REVIEW"
};
}

await setState(
env, t, "reconciled", String(fr.id), "dispatch_accepted", state.last_dispatch_at
);
}

if (age === null) {
return { ...report, recovery: "NATIVE_AUDIT_REQUIRED" };
}

if (age < c.stale) {
return { ...report, recovery: "NATIVE_RECENT" };
}

if (nr.status !== "completed" ||
nr.run_attempt !== 1) {
return { ...report, recovery: "NATIVE_AUDIT_REQUIRED" };
}

for (const status of [
"queued", "in_progress", "waiting",
"pending", "requested"
]) {
const active = await github(
env,
`${wf}/runs?branch=main&status=${status}&per_page=1`
);

if (active.workflow_runs?.length) {
return { ...report, recovery: "ACTIVE_RUN_EXISTS" };
}
}

const latest = await github(
env, `${wf}/runs?branch=main&per_page=1`
);

const last = latest.workflow_runs?.[0];

if (!last ||
last.status !== "completed" ||
now() - epoch(last.created_at) < c.cooldown) {
return { ...report, recovery: "RECENT_OR_ACTIVE_RUN" };
}

const lastJobs = await github(env,`${base}/actions/runs/${last.id}/attempts/1/jobs?per_page=100`);
if (!operationalRun(last,lastJobs.jobs,t)) {
return { ...report, recovery: "CURRENT_BASELINE_REVIEW" };
}

await env.DB.prepare(`
INSERT OR IGNORE INTO watchdog_state
(repo, status, updated_at)
VALUES (?, 'idle', ?)
`).bind(t.repo, now()).run();

const stamp = now();

const claim = await env.DB.prepare(`
UPDATE watchdog_state
SET status = 'dispatch_pending',
last_dispatch_at = ?,
lock_until = ?,
updated_at = ?
WHERE repo = ?
AND status IN ('idle', 'reconciled')
AND lock_until <= ?
AND last_dispatch_at <= ?
AND (
SELECT COUNT(*) FROM watchdog_history
WHERE repo = ?
AND event_type = 'recovery_request'
AND status = 'reserved'
AND created_at >= ?
) < ?
`).bind(
stamp, stamp + c.cooldown, stamp,
t.repo, stamp, stamp - c.cooldown,
t.repo, stamp - 86400, c.maximum
).run();

if (claim.meta.changes !== 1) {
return { ...report, recovery: "LOCK_OR_LIMIT" };
}

try {
await audit(env, t, "reserved", {
dispatch_at: stamp
});

const freshConfig = await config(env);
const freshBranch = await github(
env, `${base}/branches/main`
);

const freshRuns = await github(
env, `${wf}/runs?branch=main&per_page=1`
);

const fresh = freshRuns.workflow_runs?.[0];

if (!freshConfig.enabled ||
freshBranch.commit.sha !== t.sha ||
!fresh ||
fresh.id !== last.id ||
fresh.status !== "completed") {
await setState(env, t, "reconciled", null, "dispatch_pending", stamp);
return { ...report, recovery: "PRECHECK_ABORTED" };
}

const response = await github(
env,
`${wf}/dispatches`,
"POST",
{ ref: "main" }
);

await setState(env, t, "dispatch_accepted", null, "dispatch_pending", stamp);

await audit(env, t, "dispatch_accepted", {
http: response.http,
dispatch_at: stamp
});

return {
...report,
recovery: "DISPATCH_ACCEPTED"
};

} catch (error) {
// Do not overwrite an already acknowledged dispatch if its audit write failed.
await setState(env, t, "dispatch_uncertain", null, "dispatch_pending", stamp);

await audit(env, t, "dispatch_uncertain", {
error: error.message
});

return {
...report,
recovery: "HALTED_UNCERTAIN"
};
}

} catch (error) {
return {
repo: t.repo,
status: "UNKNOWN",
error: error.message
};
}
}

async function monitor(env) {
const c = await config(env);
const results = [];

for (const t of TARGETS) {
results.push(await inspect(env, t, c));
}

const history = await env.DB.prepare(
"SELECT COUNT(*) AS total FROM watchdog_history"
).first();

console.log(JSON.stringify({
service: "BAIOS Cloud Watchdog",
version: VERSION,
mode: c.mode,
config_valid: c.valid,
recovery_enabled: c.enabled,
checked_at: new Date().toISOString(),
database: "D1_CHECK_OK",
history_records: history.total,
results
}));
}

export default {
async fetch() {
return Response.json({
service: "BAIOS Cloud Watchdog",
version: VERSION,
trigger: "scheduled-only",
configuration: "D1-managed"
}, {
headers: { "Cache-Control": "no-store" }
});
},

async scheduled(event, env, ctx) {
ctx.waitUntil(
monitor(env).catch(error => {
console.error("WATCHDOG_ERROR", error.message);
})
);
}
};
