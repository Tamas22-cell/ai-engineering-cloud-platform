import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {benchmarkPoints} from '../src/app/llmChart.mjs';
const report=JSON.parse(readFileSync(new URL('../src/app/llm_benchmark_report.json',import.meta.url),'utf8'));
test('chart uses real benchmark throughputs in concurrency order',()=>{const r=benchmarkPoints([...report.results].reverse(),'throughput');assert.deepEqual(r.map(x=>x.concurrency),[1,2,4,8]);assert.equal(r[3].value,report.results[3].throughput_tokens_per_second);});
test('TTFT retains recorded units and missing values',()=>{assert.equal(benchmarkPoints(report.results,'ttft')[0].value,report.results[0].average_ttft_ms);assert.equal(benchmarkPoints([{...report.results[0],average_ttft_ms:null}],'ttft')[0].value,null);});
test('efficiency and speedup reference concurrency one',()=>{assert.equal(benchmarkPoints(report.results,'efficiency')[0].value,100);assert.equal(benchmarkPoints(report.results,'speedup')[0].value,1);assert.equal(benchmarkPoints(report.results.slice(1),'speedup')[0].value,null);});
test('zero error rate is a measured value and invalid metrics are rejected',()=>{assert.equal(benchmarkPoints(report.results,'errors')[0].value,0);assert.throws(()=>benchmarkPoints(report.results,'invalid'));});
