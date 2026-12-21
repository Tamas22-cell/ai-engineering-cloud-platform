/** Browser authorization is verified by the backend, never by client-supplied roles or the machine key. */
export async function proxyAgentMetrics(authorization, backend, request) {
  if (typeof authorization !== 'string' || !/^Bearer [^\s,]+$/i.test(authorization)) {
    return { status: 401, body: { error: 'Authentication required' } };
  }
  try {
    const response = await request(backend.replace(/\/$/, '') + '/agent/metrics/admin', {
      headers: { Authorization: authorization },
      cache: 'no-store',
      redirect: 'error',
      signal: AbortSignal.timeout(10000),
    });
    if (response.status === 401 || response.status === 403) {
      return { status: response.status, body: { error: 'Administrator access required' } };
    }
    if (!response.ok) return { status: 502, body: { error: 'Monitoring backend unavailable' } };
    return { status: 200, body: await response.json() };
  } catch {
    return { status: 502, body: { error: 'Monitoring request failed' } };
  }
}
