import test from 'node:test';
import assert from 'node:assert/strict';
import { summarizeSamples, scalingMetrics } from '../src/app/operationalMetrics.mjs';

test('empty samples have no invented latency or error rate', () => {
  assert.deepEqual(summarizeSamples([]), {count: 0, failures: 0, average: null, p95: null, errorRate: null});
});

test('nearest rank p95 includes failed probe durations', () => {
  const samples = Array.from({length: 20}, (_, i) => ({ms: (i+1)*10, ok: i < 18})).reverse();
  assert.deepEqual(summarizeSamples(samples), {count: 20, failures: 2, average: 105, p95: 190, errorRate: 10});
  assert.equal(samples[0].ms, 200);
});

test('single sample percentile and all failed probes', () => {
  assert.deepEqual(summarizeSamples([{ms: 20000, ok: false}]), {count: 1, failures: 1, average: 20000, p95: 20000, errorRate: 100});
});

test('throughput speedup and scaling efficiency', () => {
  assert.deepEqual(scalingMetrics(100, 25, 4), {speedup: 4, efficiency: 100});
  assert.deepEqual(scalingMetrics(75, 25, 4), {speedup: 3, efficiency: 75});
});

test('unavailable baseline or invalid input yields nulls', () => {
  for (const args of [[10,0,1],[10,10,0],[NaN,10,1],[-1,10,1],[10,Infinity,1]]) {
    assert.deepEqual(scalingMetrics(...args), {speedup: null, efficiency: null});
  }
});
