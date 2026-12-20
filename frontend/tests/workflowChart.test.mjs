import test from 'node:test';
import assert from 'node:assert/strict';
import {workflowStagePoints} from '../src/app/workflowChart.mjs';
const runs=[{id:'b',created_at:'2026-12-20',status:'failed',step_timings:{plan:2,review:null}},{id:'a',created_at:'2026-12-19',status:'success',step_timings:{plan:0,review:4}}];
test('chronological sort does not mutate source and keeps missing timing distinct from zero',()=>{const r=workflowStagePoints(runs,12);assert.deepEqual(r.stages,['plan','review']);assert.deepEqual(r.rows.map(x=>x.values),[[0,4],[2,null]]);assert.equal(runs[0].id,'b');});
test('status filter and record limit',()=>{assert.equal(workflowStagePoints(runs,1).rows[0].id,'b');assert.equal(workflowStagePoints(runs,12,'success').rows[0].id,'a');});
test('invalid timings and dates are not fabricated',()=>{const r=workflowStagePoints([{...runs[0],created_at:'invalid'},{...runs[1],step_timings:{plan:-1,review:Infinity}}],12);assert.deepEqual(r.rows[0].values,[null,null]);});
