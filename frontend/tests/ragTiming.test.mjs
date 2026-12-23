import test from 'node:test';
import assert from 'node:assert/strict';
import {ragStageSummary,tokenBreakdown} from '../src/app/ragTiming.mjs';
test('stage shares use measured sum and omit unknown timings',()=>{const r=ragStageSummary({planner:10,retriever:30,reviewer:-1});assert.equal(r.total,40);assert.equal(r.measured,2);assert.deepEqual(r.rows.map(x=>x.share),[25,75,null,null]);assert.deepEqual(r.slowest,['retriever']);});
test('zero stage timing is measured, not missing',()=>{const r=ragStageSummary({planner:0});assert.equal(r.total,0);assert.equal(r.rows[0].ms,0);assert.equal(r.rows[0].share,null);});
test('no timings produce no sum or bottleneck',()=>{assert.equal(ragStageSummary().total,null);assert.deepEqual(ragStageSummary().slowest,[]);});
test('token counts distinguish missing zero and mismatch',()=>{assert.deepEqual(tokenBreakdown({input_tokens:0,output_tokens:2,total_tokens:2}),{input:0,output:2,total:2,consistent:true});assert.equal(tokenBreakdown({total_tokens:2}).consistent,null);assert.equal(tokenBreakdown({input_tokens:1,output_tokens:2,total_tokens:9}).consistent,false);});
test('unmeasured provider tokens are unavailable, not zero',()=>{assert.deepEqual(tokenBreakdown({measured:false,input_tokens:0,output_tokens:0,total_tokens:0}),{input:null,output:null,total:null,consistent:null});});
