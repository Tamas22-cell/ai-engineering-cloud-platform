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

test('cold liveness timeout and gateway response recover within budget, preserving failed attempts', async () => {
  const calls = [], delays = [];
  let liveCalls = 0;
  const request = async (url, options) => {
    calls.push({url, options});
    if (url.endsWith('/health/live')) {
      if (++liveCalls === 1) throw new DOMException('private timeout', 'TimeoutError');
      if (liveCalls === 2) return new Response('private gateway', { status: 504 });
      return fixtures[0]();
    }
    return fixtures[calls.filter(c => !c.url.endsWith('/health/live')).length]();
  };
  const report = await productionSmoke(request, async ms => { delays.push(ms); });
  assert.equal(report.passed, true);
  assert.equal(report.checks[0].recovered, true);
  assert.deepEqual(report.checks[0].attempts.map(a => [a.status, a.reason]), [
    [null, 'request_timeout'], [504, 'invalid_response'], [200, 'ok'],
  ]);
  assert.deepEqual(delays, [3000, 3000]);
  assert.equal(calls.length, 6);
  assert.doesNotMatch(JSON.stringify(report), /private timeout|private gateway/);
});

test('persistent cold timeout fails after exactly six attempts and still checks all other contracts', async () => {
  const calls = [], delays = [];
  const request = async (url) => {
    calls.push(url);
    if (url.endsWith('/health/live')) throw new DOMException('timeout', 'TimeoutError');
    return fixtures[calls.length - 6]();
  };
  const report = await productionSmoke(request, async ms => { delays.push(ms); });
  assert.equal(report.passed, false);
  assert.equal(report.checks[0].attempts.length, 6);
  assert.equal(report.checks[0].reason, 'request_timeout');
  assert.equal(report.checks[0].recovered, false);
  assert.equal(delays.length, 5);
  assert.ok(report.checks.slice(1).every(c => c.passed && c.attempts.length === 1));
  assert.equal(calls.length, 9);
});

test('explicit unhealthy liveness and dependency or authorization failures never retry', async () => {
  const calls = [];
  const report = await productionSmoke(fixtureRequest({
    0: () => response({ status: 'unhealthy' }, 503),
    1: () => { throw new DOMException('timeout', 'TimeoutError'); },
    2: () => new Response('gateway failure', { status: 504 }),
    3: () => response({ calls: 10 }),
  }, calls), async () => { assert.fail('must not sleep'); });
  assert.equal(report.passed, false);
  assert.equal(calls.length, 4);
  assert.ok(report.checks.every(c => !c.passed && c.attempts.length === 1));
});
