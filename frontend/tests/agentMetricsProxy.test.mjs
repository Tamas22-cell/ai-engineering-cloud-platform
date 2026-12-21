import test from 'node:test';
import assert from 'node:assert/strict';
import {proxyAgentMetrics} from '../src/app/agentMetricsProxy.mjs';

test('anonymous metrics request never reaches backend', async () => {
  for (const header of [null, '', 'Basic abc', 'Bearer a, Bearer b']) {
    const result = await proxyAgentMetrics(header, 'https://fixture.invalid', async () => { throw new Error('must not fetch'); });
    assert.equal(result.status, 401);
  }
});
test('bearer is forwarded only to admin endpoint, without a machine key', async () => {
  const result = await proxyAgentMetrics('Bearer fixture', 'https://fixture.invalid/', async (url, opts) => {
    assert.equal(url,'https://fixture.invalid/agent/metrics/admin');
    assert.deepEqual(opts.headers,{Authorization:'Bearer fixture'});
    assert.equal(opts.redirect,'error');
    return Response.json({total_runs:0});
  });
  assert.deepEqual(result,{status:200,body:{total_runs:0}});
});
test('denial and upstream failure never expose metrics or raw backend details', async () => {
  for (const code of [401,403,500]) {
    const result = await proxyAgentMetrics('Bearer fixture','https://fixture.invalid',async () => Response.json({private:'not returned'}, {status:code}));
    assert.equal(result.status,code === 500 ? 502 : code);
    assert.ok(!('private' in result.body));
  }
});
