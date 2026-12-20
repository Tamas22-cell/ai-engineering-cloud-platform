'use client';
import ProbeTrendPanel from './ProbeTrendPanel';
import { useCallback, useEffect, useRef, useState } from 'react';
import { summarizeSamples } from './operationalMetrics.mjs';

const endpoints = ['/backend/health/live', '/backend/health/ready'] as const;
type Sample = { endpoint: string; ms: number; ok: boolean; status: number | null; at: string };

export default function LiveApiObservability() {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const measure = useCallback(async () => {
    if (controller.current) return;
    const run = new AbortController();
    controller.current = run;
    setBusy(true);
    const results = await Promise.all(endpoints.map(async endpoint => {
      const start = performance.now();
      let status: number | null = null;
      let ok = false;
      const timeout = setTimeout(() => run.abort(), 20000);
      try {
        const response = await fetch(endpoint, { cache: 'no-store', signal: run.signal });
        status = response.status;
        const data = await response.json() as { status?: string; database?: string };
        ok = response.ok && (endpoint.endsWith('live') ? data.status === 'ok' : data.status === 'ready' && data.database === 'connected');
      } catch {
        // Network errors, timeouts and invalid health responses are failed probes.
      } finally {
        clearTimeout(timeout);
      }
      return { endpoint, ms: Math.round(performance.now() - start), ok, status, at: new Date().toISOString() };
    }));
    if (controller.current !== run) return;
    controller.current = null;
    setSamples(previous => [...previous, ...results].slice(-120));
    setBusy(false);
  }, []);

  useEffect(() => {
    void measure();
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') void measure();
    }, 30000);
    return () => {
      window.clearInterval(timer);
      const run = controller.current;
      controller.current = null;
      run?.abort();
    };
  }, [measure]);

  return <section className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-3">
    <div className="flex flex-wrap justify-between gap-2"><h3 className="font-semibold">Live API monitoring</h3><button type="button" onClick={() => void measure()} disabled={busy} className="rounded border border-cyan-400/40 px-3 py-1 text-cyan-200">{busy ? 'Measuring...' : 'Refresh'}</button></div>
    <p className="text-xs text-slate-400">Health probes every 30 seconds while this workspace is visible. Maximum 60 samples per endpoint.</p>
    <div className="grid gap-3 sm:grid-cols-2">{endpoints.map(endpoint => {
      const data = samples.filter(x => x.endpoint === endpoint);
      const last = data[data.length - 1];
      const stats = summarizeSamples(data);
      const max = Math.max(1, ...data.map(x => x.ms));
      return <div key={endpoint} className="rounded border border-white/10 p-3 space-y-2 min-w-0">
        <p className="font-medium">{endpoint.endsWith('live') ? 'FastAPI' : 'PostgreSQL readiness'}</p>
        <p className="text-xs text-slate-400 break-all">{endpoint}</p>
        <p role="status">{!last ? 'Awaiting verification' : last.ok ? 'Healthy' : 'Unreachable / unhealthy'} · {last ? last.ms + ' ms' : '—'}</p>
        <div className="grid grid-cols-2 gap-2 text-sm">
          <div>Average: {stats.average === null ? '—' : stats.average + ' ms'}</div>
          <div>P95: {stats.p95 === null ? '—' : stats.p95 + ' ms'}</div>
          <div>Failures: {stats.failures}/{stats.count}</div>
          <div>Error rate: {stats.errorRate === null ? '—' : stats.errorRate.toFixed(1) + '%'}</div>
        </div>
        <p className="text-xs text-slate-400">{last ? 'Last check: ' + new Date(last.at).toLocaleTimeString() + ' · ' + (last.status === null ? 'No HTTP response' : 'HTTP ' + last.status) : 'No samples yet'}</p>
        <div role="img" aria-label="Measured response times, including failed probes" className="flex h-20 items-end gap-px border-b border-white/20">{data.map((x, i) => <div key={i} title={x.ms + ' ms · ' + (x.ok ? 'healthy' : 'failed')} className={x.ok ? 'flex-1 bg-cyan-400/80' : 'flex-1 bg-red-400/80'} style={{ height: Math.max(5, x.ms / max * 100) + '%' }} />)}</div>
      </div>;
    })}</div>
    <ProbeTrendPanel samples={samples} />
    <p className="text-xs text-slate-400">Browser–Vercel–Render response times, including failures, not server-side latency. P95 uses nearest rank; small samples are not a production SLO. Measurements reset when this workspace is reopened.</p>
  </section>;
}
