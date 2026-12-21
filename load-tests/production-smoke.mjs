import { pathToFileURL } from 'node:url';
import { healthMatches } from './health-contracts.mjs';

// Fixed, public production origin. No credentials, writes, redirects or retries.
const origin = 'https://ai-engineering-cloud-platform.vercel.app';
const probes = [
  ['liveness', '/backend/health/live', (r) => healthMatches(r, 'live')],
  ['database', '/backend/health/ready', (r) => healthMatches(r, 'ready')],
  ['redis', '/backend/health/integrations', (r) => healthMatches(r, 'redis')],
  ['anonymous-agent-metrics', '/api/agent-metrics', (r, headers) =>
    r.status === 401 &&
    r.json()?.error === 'Authentication required' &&
    /(?:^|,)\s*no-store\s*(?:,|$)/i.test(headers.get('cache-control') ?? '')],
];

export async function productionSmoke(request = globalThis.fetch) {
  const startedAt = new Date().toISOString();
  const checks = [];
  for (const [name, path, matches] of probes) {
    const start = performance.now();
    let status = null;
    let passed = false;
    let reason = 'request_failed';
    try {
      const response = await request(origin + path, {
        method: 'GET', redirect: 'error', cache: 'no-store',
        credentials: 'omit', signal: AbortSignal.timeout(15000),
        headers: { Accept: 'application/json' },
      });
      status = response.status;
      // Do not store or print any raw response, even on failure.
      try {
        const data = await response.json();
        passed = matches({ status, json: () => data }, response.headers);
        reason = passed ? 'ok' : 'contract_mismatch';
      } catch {
        reason = 'invalid_response';
      }
    } catch {
      // Exceptions may contain internal details; report only a fixed category.
    }
    checks.push({ name, status, passed, reason, durationMs: Math.round(performance.now() - start) });
  }
  return { startedAt, origin, checks, passed: checks.every(c => c.passed) };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const report = await productionSmoke();
  console.log(JSON.stringify(report, null, 2));
  process.exitCode = report.passed ? 0 : 1;
}
