import test from 'node:test';
import assert from 'node:assert/strict';
import {appendDependencySample,dependencySummary,parseIntegrationHealth} from '../src/app/dependencyHistory.mjs';
const a={at:'2026-12-20',ms:10,ok:true,redis:'connected',langfuse:'configured'};
const b={at:'2026-12-20',ms:20,ok:false};
test('history bounded and immutable',()=>{const old=[a];assert.deepEqual(appendDependencySample(old,b,1),[b]);assert.deepEqual(old,[a]);});
test('failed attempts included in elapsed percentile, not successful connectivity',()=>{assert.deepEqual(dependencySummary([a,b]),{total:2,successful:1,failed:1,redisConnected:1,langfuseConfigured:1,p95:20});});
test('empty samples have no percentile',()=>assert.equal(dependencySummary([]).p95,null));

test('valid response can report a Redis outage',()=>{const result=parseIntegrationHealth({redis:'disconnected',langfuse:'configured'});assert.equal(result.redis,'disconnected');assert.equal(dependencySummary([{...a,...result}]).redisConnected,0);});
for(const value of [null,{}, {redis:'up',langfuse:'configured'}, {redis:'connected',langfuse:true}]){
 test('invalid integration payload '+JSON.stringify(value),()=>assert.throws(()=>parseIntegrationHealth(value)));
}
for(const patch of [{ms:NaN},{ms:-1},{at:'invalid'},{ok:'true'},{redis:'unknown'},{ok:false}]){
 test('invalid history sample '+JSON.stringify(patch),()=>assert.throws(()=>appendDependencySample([],{...a,...patch})));
}
test('invalid history is not counted as evidence',()=>assert.equal(dependencySummary([a,{...a,ms:-1}]).total,1));
test('stored sample is independent of the caller',()=>{const sample={...a};const history=appendDependencySample([],sample);sample.redis='disconnected';assert.equal(history[0].redis,'connected');});
test('invalid history limits are rejected',()=>{for(const n of [0,31,1.5,NaN])assert.throws(()=>appendDependencySample([],a,n));});
