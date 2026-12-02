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
