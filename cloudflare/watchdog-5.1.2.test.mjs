import {test} from "node:test";
import assert from "node:assert/strict";
import {operationalRun,dispatchMatches} from "./watchdog-5.1.2.mjs";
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
