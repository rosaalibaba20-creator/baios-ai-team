const OWNER = "rosaalibaba20-creator";
const VERSION = "5.2-rc3";

const TARGETS = [
{
repo: "baios-ai-team",
workflow: "autonomous-engine.yml",
sha: "85431b3794788adacf8cec16f09caedce3b94d9c",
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
if (env.TEST_FIXTURES === "synthetic-only") {
 if (method !== "GET") throw new Error("TEST_DISPATCH_FORBIDDEN");
 const team=path.includes("/baios-ai-team/");
 const sha=team?TARGETS[0].sha:TARGETS[1].sha;
 const run={id:team?900001:900002,head_sha:sha,head_branch:"main",event:"schedule",status:"completed",conclusion:"success",run_attempt:1,created_at:new Date().toISOString(),updated_at:new Date().toISOString()};
 if(path.endsWith("/branches/main"))return {commit:{sha}};
 if(path.includes("/runs?event=schedule"))return {workflow_runs:[run]};
 if(path.includes("/runs?event=workflow_dispatch"))return {workflow_runs:[]};
 throw new Error("UNEXPECTED_TEST_REQUEST");
}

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
enabled: false && valid &&
c.mode === "continuity" &&
c.recovery_enabled === "true",
stale: 2700,
cooldown: 2700,
maximum: 32,
approval: c.team_rearm_approval ? JSON.parse(c.team_rearm_approval) : null
};
}

async function saveRun(env, t, r) {
if (!Number.isSafeInteger(r.id) || !Number.isSafeInteger(r.run_attempt) || r.run_attempt < 1) throw new Error("INVALID_RUN_IDENTITY");
// Separate immutable attempt identities from the legacy run-level history.
await env.DB.prepare(`
INSERT INTO watchdog_attempts (repo, workflow, run_id, attempt, event_type, head_sha, status, started_at, completed_at, observed_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(repo, run_id, attempt) DO UPDATE SET
status=excluded.status, completed_at=excluded.completed_at, observed_at=excluded.observed_at
WHERE watchdog_attempts.completed_at IS NULL AND watchdog_attempts.head_sha=excluded.head_sha
`).bind(t.repo,t.workflow,String(r.id),r.run_attempt,r.event,r.head_sha,r.conclusion||r.status,epoch(r.run_started_at||r.created_at),r.status==="completed"?epoch(r.updated_at):null,now()).run();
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

async function setState(env, t, status, runId, expectedStatus, stamp) {
const result = await env.DB.prepare(`
UPDATE watchdog_state
SET status = ?, last_run_id = ?,
updated_at = ?
WHERE repo = ? AND status = ? AND last_dispatch_at = ?
`).bind(status, runId, now(), t.repo, expectedStatus, stamp).run();
if (result.meta.changes !== 1) throw new Error("STATE_CAS_CONFLICT");
}

// Explicit operator-approved transition only; no inference from timestamps.
// Historical failure is never changed. A new approved SHA is required.
function recoveryReview(state, approval, failedRun, ledgerRecord, target, latestMain) {
  if (!state || state.status !== "dispatch_accepted" || !approval ||
      target.repo !== "baios-ai-team" || approval.repo !== target.repo ||
      approval.dispatch_at !== state.last_dispatch_at ||
      approval.failed_run_id !== String(failedRun?.id) ||
      failedRun?.event !== "workflow_dispatch" ||
      failedRun?.status !== "completed" || failedRun?.conclusion !== "failure" ||
      failedRun?.run_attempt !== 1 || failedRun?.head_sha !== approval.old_sha ||
      approval.new_sha !== target.sha || latestMain !== target.sha ||
      approval.old_sha === approval.new_sha ||
      !/^[a-f0-9]{40}$/.test(approval.old_sha) || !/^[a-f0-9]{40}$/.test(approval.new_sha) ||
      failedRun?.head_branch !== "main" ||
      !ledgerRecord || ledgerRecord.state !== "validation_failed" ||
      ledgerRecord.owner?.[0] !== failedRun.id || ledgerRecord.owner?.[1] !== 1 ||
      (ledgerRecord.recovery_batches ?? 0) !== 0) return "BLOCKED";
  return "ELIGIBLE_FOR_OPERATOR_REARM";
}

async function inspect(env, t, c) {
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

const nr = native.workflow_runs?.[0];
const fr = fallback.workflow_runs?.[0];

for (const r of [
...(native.workflow_runs || []),
...(fallback.workflow_runs || [])
]) {
await saveRun(env, t, r);
}

const age = nr ? now() - epoch(nr.created_at) : null;

const report = {
repo: t.repo,
sha_match: branch.commit.sha === t.sha,
native_run_id: nr?.id || null,
native_attempt: nr?.run_attempt || null,
native_result: nr?.conclusion || null,
minutes_since_schedule:
age === null ? null : Math.floor(age / 60),
native_status: !nr ? "NO_SCHEDULE" :
age >= c.stale ? "STALE" : "RECENT",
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

report.operational_success =
fr.status === "completed" &&
fr.conclusion === "success" &&
fr.run_attempt === 1 &&
fr.head_sha === t.sha &&
jobs.jobs.some(j =>
j.name === t.job &&
j.conclusion === "success"
);
}

// Read-only recovery review; never mutates the lock or sends dispatch.
if (t.repo === "baios-ai-team" && state?.status === "dispatch_accepted") {
  report.rearm_review = "NO_APPROVAL";
  if (c.approval) {
    const approval = c.approval;
    if (approval.repo === t.repo && /^[0-9]{1,20}$/.test(approval.failed_run_id)) {
      const failed = await github(env, `${base}/actions/runs/${approval.failed_run_id}/attempts/1`);
      const raw = await github(env, `${base}/contents/state/runtime-missions.json?ref=baios-agent-state`);
      if (raw.encoding !== "base64" || typeof raw.content !== "string") throw new Error("INVALID_LEDGER");
      const ledger = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(raw.content.replace(/\s/g, "")), c => c.charCodeAt(0))));
      report.rearm_review = recoveryReview(state, approval, failed, ledger["club-report-summary"], t, branch.commit.sha);
    } else report.rearm_review = "BLOCKED";
  }
}

if (!c.enabled) {
return {
...report,
recovery: "READ_ONLY",
saved_state: state?.status || null
};
}

if (!report.sha_match ||
!nr || nr.head_sha !== t.sha) {
return { ...report, recovery: "SHA_OR_BASELINE_BLOCK" };
}

if (state && [
"dispatch_pending",
"dispatch_uncertain"
].includes(state.status)) {
return { ...report, recovery: "MANUAL_AUDIT_REQUIRED" };
}

if (state?.status === "dispatch_accepted") {
const matches = (fallback.workflow_runs || [])
.filter(r =>
epoch(r.created_at) >= state.last_dispatch_at - 10 &&
r.head_sha === t.sha
);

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

if (last.conclusion !== "success") {
return { ...report, recovery: "FAILED_RUN_REVIEW" };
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
async fetch(request, env) {
if (env.TEST_FIXTURES === "synthetic-only" && new URL(request.url).pathname === "/self-test" && request.method === "GET") {
 const c=await config(env); if(c.enabled)throw new Error("DISPATCH_ENABLED");
 const results=[];for(const t of TARGETS)results.push(await inspect(env,t,c));
 return Response.json({synthetic:true,results,pass:results.every(r=>r.recovery==="READ_ONLY"&&r.sha_match===true)});
}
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