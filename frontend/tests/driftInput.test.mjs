import test from 'node:test';
import assert from 'node:assert/strict';
import {parseDriftMetrics} from '../src/app/driftInput.mjs';
const valid={faithfulness:'0.9',answer_relevancy:'1',hallucination_rate:'0',latency_ms:'200',throughput:'10'};
test('valid measurements and true zero rate',()=>assert.deepEqual(parseDriftMetrics(valid),{faithfulness:0.9,answer_relevancy:1,hallucination_rate:0,latency_ms:200,throughput:10}));
test('missing blank and nonfinite measurements rejected',()=>{for(const value of ['', ' ', 'Infinity',undefined])assert.throws(()=>parseDriftMetrics({...valid,faithfulness:value}));});
test('bounds match backend',()=>{assert.throws(()=>parseDriftMetrics({...valid,latency_ms:'0'}));assert.throws(()=>parseDriftMetrics({...valid,hallucination_rate:'1.01'}));assert.throws(()=>parseDriftMetrics({...valid,throughput:'-1'}));});
