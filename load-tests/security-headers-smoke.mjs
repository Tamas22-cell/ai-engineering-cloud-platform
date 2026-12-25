import { pathToFileURL } from 'node:url';

// Public header-only evidence; never infer CSP enforcement or penetration-test coverage.
const url = 'https://ai-engineering-cloud-platform.vercel.app/';

export async function securityHeadersSmoke(request = globalThis.fetch) {
  const report = {
    scope: 'public_frontend_security_headers',
    status: null, passed: false, checks: {},
    cspEnforcementVerified: false, penetrationTestVerified: false,
  };
  try {
    const response = await request(url, {
      method: 'GET', redirect: 'error', credentials: 'omit',
      cache: 'no-store', signal: AbortSignal.timeout(15000),
      headers: { Accept: 'text/html' },
    });
    report.status = response.status;
    const h = response.headers;
    const hsts = h.get('strict-transport-security') ?? '';
    const maxAge = /(?:^|;)\s*max-age=(\d+)\s*(?:;|$)/i.exec(hsts);
    const permissions = (h.get('permissions-policy') ?? '').split(',').map(s => s.trim());
    const csp = (h.get('content-security-policy-report-only') ?? '').split(';').map(s => s.trim());
    report.checks = {
      http200: response.status === 200,
      hsts: Boolean(maxAge && Number(maxAge[1]) >= 31536000 && /(?:^|;)\s*includeSubDomains\s*(?:;|$)/i.test(hsts)),
      frameDeny: (h.get('x-frame-options') ?? '').toUpperCase() === 'DENY',
      nosniff: (h.get('x-content-type-options') ?? '').toLowerCase() === 'nosniff',
      referrerPolicy: h.get('referrer-policy') === 'strict-origin-when-cross-origin',
      permissionsPolicy: ['camera=()', 'microphone=()', 'geolocation=()'].every(p => permissions.includes(p)),
      cspReportOnly: ["default-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'"].every(p => csp.includes(p)),
      poweredByHidden: !h.has('x-powered-by'),
    };
    report.passed = Object.values(report.checks).every(Boolean);
    await response.body?.cancel();
  } catch {
    report.passed = false;
    report.reason = 'request_or_response_failed';
  }
  return report;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const report = await securityHeadersSmoke();
  console.log(JSON.stringify(report, null, 2));
  process.exitCode = report.passed ? 0 : 1;
}
