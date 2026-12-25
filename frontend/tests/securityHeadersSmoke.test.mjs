import test from 'node:test';
import assert from 'node:assert/strict';
import { securityHeadersSmoke } from '../../load-tests/security-headers-smoke.mjs';

const headers = {
  'strict-transport-security': 'max-age=63072000; includeSubDomains; preload',
  'x-frame-options': 'DENY',
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'permissions-policy': 'camera=(), microphone=(), geolocation=()',
  'content-security-policy-report-only': "default-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'",
};
const request = (h = headers, status = 200) =>
  async () => new Response('private response body', { status, headers: h });

test('public security header contract uses one anonymous bounded GET', async () => {
  const calls = [];
  const result = await securityHeadersSmoke(async (url, options) => {
    calls.push({url, options});
    return request()();
  });
  assert.equal(result.passed, true);
  assert.equal(result.cspEnforcementVerified, false);
  assert.equal(result.penetrationTestVerified, false);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'https://ai-engineering-cloud-platform.vercel.app/');
  assert.equal(calls[0].options.method, 'GET');
  assert.equal(calls[0].options.credentials, 'omit');
  assert.equal(calls[0].options.redirect, 'error');
  assert.ok(calls[0].options.signal instanceof AbortSignal);
  assert.doesNotMatch(JSON.stringify(result), /private response body/);
});

test('missing or weakened protections fail closed', async () => {
  for (const name of Object.keys(headers)) {
    const h = {...headers};
    delete h[name];
    assert.equal((await securityHeadersSmoke(request(h))).passed, false, name);
  }
  for (const patch of [
    {'strict-transport-security': 'max-age=0; includeSubDomains'},
    {'x-frame-options': 'SAMEORIGIN'},
    {'permissions-policy': 'camera=*, microphone=(), geolocation=()'},
    {'content-security-policy-report-only': "default-src *"},
    {'x-powered-by': 'Next.js'},
  ]) {
    assert.equal((await securityHeadersSmoke(request({...headers, ...patch}))).passed, false);
  }
  assert.equal((await securityHeadersSmoke(request(headers, 503))).passed, false);
});

test('request failure does not disclose exception content', async () => {
  const result = await securityHeadersSmoke(async () => { throw new Error('private-error'); });
  assert.equal(result.passed, false);
  assert.doesNotMatch(JSON.stringify(result), /private-error/);
});
