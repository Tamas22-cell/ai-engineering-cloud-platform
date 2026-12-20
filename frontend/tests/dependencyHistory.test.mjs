import test from 'node:test';
import assert from 'node:assert/strict';
import {appendDependencySample,dependencySummary} from '../src/app/dependencyHistory.mjs';
const a={at:'2026-12-20',ms:10,ok:true,redis:'connected',langfuse:'configured'};
const b={at:'2026-12-20',ms:20,ok:false};
test('history bounded and immutable',()=>{const old=[a];assert.deepEqual(appendDependencySample(old,b,1),[b]);assert.deepEqual(old,[a]);});
test('failed attempts included in elapsed percentile, not successful connectivity',()=>{assert.deepEqual(dependencySummary([a,b]),{total:2,successful:1,failed:1,redisConnected:1,langfuseConfigured:1,p95:20});});
test('empty samples have no percentile',()=>assert.equal(dependencySummary([]).p95,null));
