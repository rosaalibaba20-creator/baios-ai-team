import {test} from "node:test";
import assert from "node:assert/strict";
import {operationalRun,dispatchMatches,observeNative,inspect} from "./watchdog-5.1.2.mjs";
const target={sha:"a".repeat(40),workflow:"autonomous-engine.yml",job:"cycle"};
const run={id:123,head_sha:target.sha,head_branch:"main",path:".github/workflows/"+target.workflow,
run_attempt:1,status:"completed",conclusion:"success",event:"push",created_at:"2026-12-02T12:00:02Z"};
const job={name:"cycle",status:"completed",conclusion:"success",run_id:123,run_attempt:1};
test("current exact-head push permits emergency continuity evidence only",()=>{
 assert.equal(operationalRun(run,[job],target),true);
 assert.equal(operationalRun({...run,event:"schedule"},[job],target),true);
});
test("wrong head, workflow, rerun or skipped cycle fail closed",()=>{
 for(const patch of [{head_sha:"b".repeat(40)},{path:".github/workflows/other.yml"},{run_attempt:2},
 {event:"pull_request"},{head_branch:"other"},{conclusion:"failure"}])
 assert.equal(operationalRun({...run,...patch},[job],target),false);
 for(const patch of [{conclusion:"skipped"},{run_attempt:2},{run_id:999},{status:"in_progress"}])
 assert.equal(operationalRun(run,[{...job,...patch}],target),false);
 assert.equal(operationalRun(run,[job,job],target),false);
 assert.equal(operationalRun(run,[job],{...target,sha:"__TEAM_RELEASE_SHA__"}),false);
});
test("dispatch reconciliation binds one bounded time window and exact revision",()=>{
 const state={last_dispatch_at:Date.parse("2026-12-02T12:00:00Z")/1000};
 const valid={...run,event:"workflow_dispatch"};
 assert.deepEqual(dispatchMatches([valid,run,{...valid,id:124,created_at:"2026-12-02T12:06:00Z"},
 {...valid,id:125,head_sha:"b".repeat(40)},{...valid,id:126,run_attempt:2}],state,target),[valid]);
 assert.equal(dispatchMatches([valid,{...valid,id:127}],state,target).length,2);
});

test("historical native runs are visible but not a current baseline", () => {
 const historical = {...run, event: "schedule", head_sha: "b".repeat(40)};
 const observation = observeNative([historical], target, Date.parse("2026-12-02T12:20:00Z")/1000, 2700);
 assert.equal(observation.run, null);
 assert.equal(observation.historical.id, historical.id);
 assert.equal(observation.status, "NO_CURRENT_SCHEDULE");
 assert.equal(observation.age, null);
});

test("only the exact workflow, head and branch can establish native cadence", () => {
 const good = {...run, event: "schedule", id: 456};
 const noise = [
  {...good, id: 111, event: "workflow_dispatch"},
  {...good, id: 112, head_branch: "not-main"},
  {...good, id: 113, path: ".github/workflows/other.yml"},
  {...good, id: 114, head_sha: "b".repeat(40)}
 ];
 const after20 = Date.parse("2026-12-02T12:20:00Z")/1000;
 const afterHour = Date.parse("2026-12-02T13:00:00Z")/1000;
 assert.equal(observeNative([...noise, good], target, after20, 2700).run.id, good.id);
 assert.equal(observeNative([...noise, good], target, after20, 2700).status, "RECENT");
 assert.equal(observeNative([...noise, good], target, afterHour, 2700).status, "STALE");
 assert.equal(observeNative(noise.slice(0, 3), target, after20, 2700).status, "NO_SCHEDULE");
});

test("invalid first-seen timestamps cannot permit continuity; reruns still require audit", () => {
 const good = {...run, event: "schedule"};
 const currentTime = Date.parse("2026-12-02T12:20:00Z")/1000;
 assert.equal(observeNative([{...good,created_at:"invalid"}], target, currentTime, 2700).status, "NATIVE_TIMESTAMP_INVALID");
 assert.equal(observeNative([{...good,created_at:"2026-12-02T13:20:00Z"}], target, currentTime, 2700).status, "NATIVE_TIMESTAMP_INVALID");
 const rerun = observeNative([{...good,run_attempt:2}], target, currentTime, 2700);
 assert.equal(rerun.run.run_attempt, 2);
 assert.equal(rerun.status, "NATIVE_AUDIT_REQUIRED");
 assert.equal(rerun.age, null);
});

test("continuity does not dispatch when GitHub has only a historical native success", async t => {
 const historical = {...run,event:"schedule",head_sha:"b".repeat(40)};
 const seen = [];
 const requests = [];
 t.mock.method(globalThis,"fetch",async (url,options) => {
  requests.push([url,options.method]);
  if(url.endsWith("/branches/main")) return Response.json({commit:{sha:target.sha}});
  if(url.includes("event=workflow_dispatch") || url.includes("head_sha=")) return Response.json({workflow_runs:[]});
  if(url.includes("event=schedule")) return Response.json({workflow_runs:[historical]});
  throw Error("Unexpected API call");
 });
 const env = {GITHUB_TOKEN:"synthetic",DB:{prepare:sql => ({bind:(...args) => ({
  run:async () => {seen.push([sql,args]); return {meta:{changes:1}};},
  first:async () => ({status:"reconciled"})
 })})}};
 const result = await inspect(env,{...target,repo:"synthetic"},{enabled:true,stale:2700});
 assert.equal(result.native_status,"NO_CURRENT_SCHEDULE");
 assert.equal(result.historical_native_run_id,historical.id);
 assert.equal(result.recovery,"SHA_OR_BASELINE_BLOCK");
 assert.equal(seen.length,1);
 assert.ok(seen[0][0].includes("INSERT INTO watchdog_history"));
 assert.ok(requests.some(([url])=>url.includes("head_sha="+target.sha)));
 assert.ok(requests.every(([,method])=>method==="GET"));
});
