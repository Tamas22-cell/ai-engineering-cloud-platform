import test from 'node:test';
import assert from 'node:assert/strict';
import {parsePerformanceReport,comparePerformanceReports} from '../src/app/performanceDrift.mjs';
const raw={model:'m',engine:'vLLM',timestamp:'2026-12-13T00:00:00Z',results:[{concurrency:1,requests:16,successful:16,failed:0,latency_p95:4,throughput_tokens_per_second:20}]};
const next=(patch={})=>({...raw,timestamp:'2026-12-20T00:00:00Z',results:[{...raw.results[0],...patch}]});
test('converts seconds to ms and calculates threshold boundaries',()=>{const r=comparePerformanceReports(parsePerformanceReport(raw),parsePerformanceReport(next({latency_p95:5,throughput_tokens_per_second:12})),1);assert.equal(r.metrics[0].baseline,4000);assert.equal(r.metrics[0].status,'WARNING');assert.equal(r.metrics[1].status,'CRITICAL');assert.equal(r.score,100);});
test('same or older report rejected',()=>assert.throws(()=>comparePerformanceReports(parsePerformanceReport(raw),parsePerformanceReport(raw),1)));
test('failed or missing data not treated as healthy',()=>{assert.throws(()=>comparePerformanceReports(parsePerformanceReport(raw),parsePerformanceReport(next({successful:15,failed:1})),1));assert.throws(()=>comparePerformanceReports(parsePerformanceReport(raw),parsePerformanceReport(next({latency_p95:null})),1));});
test('model engine and request counts must match',()=>{for(const r of [{...next(),model:'other'},{...next(),engine:'other'},next({requests:8,successful:8})])assert.throws(()=>comparePerformanceReports(parsePerformanceReport(raw),parsePerformanceReport(r),1));});
