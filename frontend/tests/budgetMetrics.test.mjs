import test from 'node:test';
import assert from 'node:assert/strict';
import { budgetSummary } from '../src/app/budgetMetrics.mjs';
const report = (cost, requests = 10, priced = requests) => ({estimated_cost_usd: cost, requests, priced_requests: priced});
test('budget below warning, at warning, and at or beyond limit', () => {
  assert.deepEqual(budgetSummary(report('5'), '10', 80), {status:'ok', utilization:50, remaining:5});
  assert.equal(budgetSummary(report('8'), '10', 80).status, 'warning');
  assert.equal(budgetSummary(report('10'), '10', 80).status, 'exceeded');
  assert.equal(budgetSummary(report('12'), '10', 80).remaining, 0);
});
test('incomplete pricing never produces a reassuring budget result', () => {
  assert.equal(budgetSummary(report('0', 10, 0), '10', 80).status, 'unavailable');
  assert.equal(budgetSummary(report('1', 10, 5), '10', 80).status, 'unavailable');
});
test('zero recorded requests and zero cost is valid', () => {
  assert.equal(budgetSummary(report('0', 0), '10', 80).status, 'ok');
});
test('invalid budgets and warning thresholds are rejected', () => {
  for (const value of ['', ' ', '0', '-1', 'Infinity', '1000001']) assert.equal(budgetSummary(report('1'), value, 80).status, 'invalid');
  for (const threshold of [0, 101, NaN, 20.5]) assert.equal(budgetSummary(report('1'), '10', threshold).status, 'invalid');
});
test('invalid cost data does not become zero', () => {
  for (const cost of ['', ' ', '-1', 'NaN', 'Infinity']) assert.equal(budgetSummary(report(cost), '10', 80).status, 'unavailable');
  assert.equal(budgetSummary(report('1', 0), '10', 80).status, 'unavailable');
});
