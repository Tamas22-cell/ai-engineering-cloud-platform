import test from 'node:test';
import assert from 'node:assert/strict';
import { productionSmoke } from '../../load-tests/production-smoke.mjs';

const response = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers });

const fixtures = [
  () => response({ status: 'ok' }),
  () => response({ status: 'ready', database: 'connected' }),
  () => response({ redis: 'connected', langfuse: 'configured' }),
  () => response({ error: 'Authentication required' }, 401, { 'cache-control': 'no-store' }),
];

function fixtureRequest(overrides = {}, calls = []) {
  let index = 0;
  return async (url, options) => {
    calls.push({ url, options });
    const i = index++;
    return (overrides[i] ?? fixtures[i])();
  };
}

test('production smoke requires all contracts and sends only bounded anonymous GET requests', async () => {
  const calls = [];
  const report = await productionSmoke(fixtureRequest({}, calls));
  assert.equal(report.passed, true);
  assert.deepEqual(report.checks.map(c => c.status), [200, 200, 200, 401]);
  assert.deepEqual(calls.map(c => c.url), [
    'https://ai-engineering-cloud-platform.vercel.app/backend/health/live',
    'https://ai-engineering-cloud-platform.vercel.app/backend/health/ready',
    'https://ai-engineering-cloud-platform.vercel.app/backend/health/integrations',
    'https://ai-engineering-cloud-platform.vercel.app/api/agent-metrics',
  ]);
  for (const { options } of calls) {
    assert.equal(options.method, 'GET');
    assert.equal(options.redirect, 'error');
    assert.equal(options.credentials, 'omit');
    assert.equal(options.cache, 'no-store');
    assert.ok(options.signal instanceof AbortSignal);
    assert.deepEqual(options.headers, { Accept: 'application/json' });
  }
});

test('rejects unhealthy dependencies, anonymous access and missing cache protection', async () => {
  const scenarios = [
    [0, () => response({ status: 'unexpected' })],
    [1, () => response({ status: 'ready', database: 'disconnected' })],
    [2, () => response({ redis: 'disconnected' })],
    [3, () => response({ calls: 10 })],
    [3, () => response({ error: 'Authentication required' }, 401)],
    [3, () => response({ error: 'Other error' }, 401, { 'cache-control': 'no-store' })],
  ];
  for (const [index, fixture] of scenarios) {
    const report = await productionSmoke(fixtureRequest({ [index]: fixture }));
    assert.equal(report.passed, false);
    assert.equal(report.checks[index].passed, false);
    assert.equal(report.checks.length, 4);
  }
});

test('network errors and malformed JSON fail closed without leaking response data', async () => {
  const report = await productionSmoke(fixtureRequest({
    0: () => { throw new Error('private-error'); },
    1: () => new Response('private-response', { status: 200 }),
  }));
  assert.equal(report.passed, false);
  assert.equal(report.checks[0].reason, 'request_failed');
  assert.equal(report.checks[1].reason, 'invalid_response');
  assert.doesNotMatch(JSON.stringify(report), /private-error|private-response/);
  assert.equal(report.checks[3].passed, true);
});
