import test from 'node:test';
import assert from 'node:assert/strict';
import {loadRuns,loadComparison,thresholdChecks} from '../src/app/performanceChart.mjs';
test('recorded totals and units',()=>{assert.equal(loadRuns.reduce((s,r)=>s+r.requests,0),64029);assert.equal(loadRuns[1].p95,1150);assert.equal(loadRuns[1].p99,1380);});
test('common scale includes thresholds',()=>{const r=loadComparison(loadRuns,'p95');assert.equal(r[1].targetPercent,100);assert.ok(r[0].percent<r[0].targetPercent);assert.ok(r[1].percent<r[1].targetPercent);});
test('throughput uses common scale without latency thresholds',()=>{const r=loadComparison(loadRuns,'throughput');assert.equal(r[1].percent,100);assert.equal(r[0].target,null);assert.ok(r[0].percent<100);});
test('latency checks and invalid metric',()=>{assert.equal(thresholdChecks(loadRuns).filter(r=>r.passed).length,4);assert.throws(()=>loadComparison(loadRuns,'invalid'));});
