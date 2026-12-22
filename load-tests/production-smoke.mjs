import { pathToFileURL } from 'node:url';
import { healthMatches } from './health-contracts.mjs';

// Fixed, public production origin. No credentials, writes or redirects.
// Render Free may need over a minute to start; allow bounded liveness recovery.
const maxLiveAttempts = 6;
const timeoutMs = 15000;
const retryDelayMs = 3000;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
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

async function probeOnce(request, path, matches) {
  const start = performance.now();
  let status = null;
  let passed = false;
  let reason = 'request_failed';
  let retryable = false;
  const signal = AbortSignal.timeout(timeoutMs);
  try {
    const response = await request(origin + path, {
      method: 'GET', redirect: 'error', cache: 'no-store',
      credentials: 'omit', signal,
      headers: { Accept: 'application/json' },
    });
    status = response.status;
    // Do not store or print any raw response, even on failure.
    try {
      const data = await response.json();
      passed = matches({ status, json: () => data }, response.headers);
      reason = passed ? 'ok' : 'contract_mismatch';
    } catch {
      reason = signal.aborted ? 'request_timeout' : 'invalid_response';
    }
    // A gateway failure may indicate a proxy waiting for the cold backend.
    // Do not retry an explicit unhealthy application response (e.g. JSON 503).
    retryable = [502, 504].includes(status) ||
      (status === 503 && reason === 'invalid_response') ||
      reason === 'request_timeout';
  } catch (error) {
    // Exceptions may contain internal details; report only a fixed category.
    retryable = signal.aborted || error?.name === 'TimeoutError';
    reason = retryable ? 'request_timeout' : 'request_failed';
  }
  return {
    result: { status, passed, reason, durationMs: Math.round(performance.now() - start) },
    retryable,
  };
}

export async function productionSmoke(request = globalThis.fetch, sleep = pause) {
  const startedAt = new Date().toISOString();
  const checks = [];
  for (const [name, path, matches] of probes) {
    const start = performance.now();
    const attempts = [];
    // Only the liveness probe can wait for a cold start (up to 105s).
    // Database, Redis and authorization still have exactly one 15s check.
    const limit = name === 'liveness' ? maxLiveAttempts : 1;
    for (let i = 0; i < limit; i++) {
      const { result, retryable } = await probeOnce(request, path, matches);
      attempts.push(result);
      if (result.passed || !retryable || i + 1 === limit) break;
      await sleep(retryDelayMs);
    }
    const last = attempts.at(-1);
    checks.push({
      name, ...last, durationMs: Math.round(performance.now() - start),
      attempts, recovered: attempts.length > 1 && last.passed,
    });
  }
  return { startedAt, origin, checks, passed: checks.every(c => c.passed) };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const report = await productionSmoke();
  console.log(JSON.stringify(report, null, 2));
  process.exitCode = report.passed ? 0 : 1;
}
