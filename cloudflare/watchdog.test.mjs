import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
const source = await readFile(new URL('./watchdog-5.2-rc1.mjs', import.meta.url),'utf8');
function load() {
 const context = vm.createContext({Date, JSON, Error});
 vm.runInContext(source.replace('export default {','globalThis.worker = {')+'\nglobalThis.api={config,setState};',context);
 return context.api;
}
test('continuity config cannot enable dispatch in RC1', async()=>{
 const values={mode:'continuity',recovery_enabled:'true',stale_minutes:'45',cooldown_minutes:'45',max_dispatches_per_repo_24h:'32',halt_on_uncertain:'true'};
 const env={DB:{prepare:()=>({all:async()=>({results:Object.entries(values).map(([config_key,config_value])=>({config_key,config_value}))})})}};
 const c=await load().config(env);
 assert.equal(c.valid,true);assert.equal(c.enabled,false);
});
test('conditional update refuses stale claim',async()=>{
 let args,sql;
 const env={DB:{prepare:s=>{sql=s;return {bind:(...a)=>{args=a;return {run:async()=>({meta:{changes:0}})}}}}}};
 await assert.rejects(load().setState(env,{repo:'team'},'reconciled','123','dispatch_accepted',42),/STATE_CAS_CONFLICT/);
 assert.match(sql,/WHERE repo = \? AND status = \? AND last_dispatch_at = \?/);
 assert.deepEqual(args.slice(-3),['team','dispatch_accepted',42]);
});
test('conditional update accepts matching claim',async()=>{
 const env={DB:{prepare:()=>({bind:()=>({run:async()=>({meta:{changes:1}})})})}};
 await load().setState(env,{repo:'team'},'reconciled','123','dispatch_accepted',42);
});

const rc3 = await readFile(new URL('./watchdog-5.2-rc3.mjs', import.meta.url),'utf8');
function loadRC3() {
 const context=vm.createContext({Date,JSON,Error});
 vm.runInContext(rc3.replace('export default {','globalThis.worker = {')+'\nglobalThis.api={config,recoveryReview};',context);
 return context.api;
}
const oldSHA='a'.repeat(40), newSHA='b'.repeat(40);
function fixture(){
 return [{status:'dispatch_accepted',last_dispatch_at:42},{repo:'baios-ai-team',dispatch_at:42,failed_run_id:'123',old_sha:oldSHA,new_sha:newSHA},{id:123,event:'workflow_dispatch',status:'completed',conclusion:'failure',run_attempt:1,head_sha:oldSHA,head_branch:'main',path:'.github/workflows/autonomous-engine.yml',created_at:new Date(42000).toISOString()},{state:'validation_failed',owner:[123,1],recovery_batches:0},{repo:'baios-ai-team',sha:newSHA,workflow:'autonomous-engine.yml'},newSHA];
}
test('RC3 exact approved failure is eligible for review only',()=>{
 assert.equal(loadRC3().recoveryReview(...fixture()),'ELIGIBLE_FOR_OPERATOR_REARM');
});
for(const [name,index,patch] of [
 ['ambiguous state',0,{status:'dispatch_uncertain'}],
 ['stale approval',1,{dispatch_at:41}],
 ['wrong run',1,{failed_run_id:'124'}],
 ['wrong branch',2,{head_branch:'dev'}],
 ['rerun',2,{run_attempt:2}],
 ['success',2,{conclusion:'success'}],
 ['wrong old SHA',2,{head_sha:newSHA}],
 ['interrupted mission',3,{state:'interrupted'}],
 ['already recovered',3,{recovery_batches:1}],
 ['wrong mission owner',3,{owner:[124,1]}],
 ['wrong repository',4,{repo:'baios-core'}],
 ['wrong target SHA',4,{sha:oldSHA}]
]){
 test('RC3 blocks '+name,()=>{
   const args=fixture();Object.assign(args[index],patch);
   assert.equal(loadRC3().recoveryReview(...args),'BLOCKED');
 });
}
test('RC3 blocks missing approval and changed main',()=>{
 const args=fixture();args[1]=null;
 assert.equal(loadRC3().recoveryReview(...args),'BLOCKED');
 const other=fixture();other[5]=oldSHA;
 assert.equal(loadRC3().recoveryReview(...other),'BLOCKED');
});

for(const [name,patch] of [
 ['wrong workflow',{path:'.github/workflows/other.yml'}],
 ['missing time',{created_at:null}],
 ['unrelated earlier run',{created_at:new Date(1000).toISOString()}],
 ['unrelated later run',{created_at:new Date(400000).toISOString()}]
]){
 test('RC3 blocks '+name,()=>{
  const args=fixture();Object.assign(args[2],patch);
  assert.equal(loadRC3().recoveryReview(...args),'BLOCKED');
 });
}

function loadInspect(fetch) {
 const context=vm.createContext({Date,JSON,Error,fetch,TextDecoder,Uint8Array,atob});
 vm.runInContext(rc3.replace('export default {','globalThis.worker = {')+'\nglobalThis.api={inspect};',context);
 return context.api.inspect;
}
for(const scenario of ['valid','wrong-job','missing-approval','changed-main']){
 test('RC3 integrated read-only inspection: '+scenario,async()=>{
  const [state,approval,failed,record,target]=fixture();
  const calls=[];
  const reply=data=>({ok:true,json:async()=>data});
  const fetch=async(url,options)=>{
   assert.equal(options.method,'GET');
   calls.push(url);
   if(url.endsWith('/branches/main'))return reply({commit:{sha:scenario==='changed-main'?oldSHA:newSHA}});
   if(url.includes('/runs?event='))return reply({workflow_runs:[]});
   if(url.endsWith('/attempts/1'))return reply(failed);
   if(url.includes('/attempts/1/jobs?'))return reply({jobs:[{name:scenario==='wrong-job'?'verify':'cycle',status:'completed',conclusion:'failure',run_id:123,run_attempt:1}]});
   if(url.includes('/contents/state/runtime-missions.json'))return reply({encoding:'base64',content:Buffer.from(JSON.stringify({'club-report-summary':record})).toString('base64')});
   throw new Error('Unexpected URL: '+url);
  };
  const env={GITHUB_TOKEN:'synthetic',DB:{prepare:sql=>{
    assert.match(sql,/^SELECT \* FROM watchdog_state/);
    return {bind:()=>({first:async()=>state})};
  }}};
  const result=await loadInspect(fetch)(env,{...target,job:'cycle'},{enabled:false,stale:2700,approval:scenario==='missing-approval'?null:approval});
  assert.equal(result.recovery,'READ_ONLY');
  assert.equal(result.rearm_review,scenario==='valid'?'ELIGIBLE_FOR_OPERATOR_REARM':scenario==='missing-approval'?'NO_APPROVAL':'BLOCKED');
  if(scenario==='missing-approval')assert.equal(calls.length,3);
 });
}
