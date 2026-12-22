'use client';

import { useEffect, useState } from 'react';

type Evidence = {
  state: 'passed' | 'failed' | 'pending' | 'not-verified';
  commit: string | null;
  event: 'schedule' | 'push' | 'workflow_dispatch' | null;
  runAt: string | null;
  stale: boolean;
  checkedAt: string;
  url: string;
};

const history = 'https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/workflows/production-smoke.yml';
const labels = {
  passed: 'Passed', failed: 'Failed', pending: 'Running / queued', 'not-verified': 'Not verified',
} as const;
const eventLabels = { schedule: 'Scheduled', push: 'Smoke change', workflow_dispatch: 'Manual' } as const;

export default function ProductionSmokePanel({ refresh }: { refresh: number }) {
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setEvidence(null);
    async function check() {
      try {
        const response = await fetch('/api/production-smoke', {
          cache: 'no-store', signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
        });
        if (!response.ok) throw new Error('Unavailable');
        const result = await response.json() as Evidence;
        if (!(result.state in labels)) throw new Error('Invalid result');
        if (!controller.signal.aborted) setEvidence(result);
      } catch {
        if (!controller.signal.aborted) setEvidence(null);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void check();
    return () => controller.abort();
  }, [refresh]);
  const label = loading ? 'Checking…' : !evidence ? 'Unavailable'
    : evidence.stale ? 'Stale · ' + labels[evidence.state] : labels[evidence.state];
  const tone = evidence?.state === 'passed' && !evidence.stale && !loading ? 'text-emerald-300'
    : evidence?.state === 'failed' && !loading ? 'text-rose-300' : 'text-amber-200';
  return (
    <section className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-3" aria-label="Production smoke evidence">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-semibold">Production smoke · public contracts</h3>
        <a href={evidence?.url ?? history} target="_blank" rel="noopener noreferrer" className="text-sm text-cyan-300 underline">Open smoke run</a>
      </div>
      <p className={`text-xl font-semibold ${tone}`} role="status">{label}</p>
      {evidence?.runAt && <p className="text-xs text-slate-400 break-words">
        Latest main run: {evidence.event ? eventLabels[evidence.event] : 'Unknown'} · {new Date(evidence.runAt).toLocaleString('hu-HU')} · commit {evidence.commit?.slice(0, 7)}
      </p>}
      {evidence?.stale && <p className="text-xs text-amber-200">No recent run in over 48 hours.</p>}
      <p className="text-sm text-slate-300">Checks liveness, PostgreSQL, Redis and rejection of unauthenticated agent metrics. This is a point-in-time GitHub result, not live uptime or full release approval.</p>
      {evidence && <p className="text-xs text-slate-500">Evidence checked: {new Date(evidence.checkedAt).toLocaleString('hu-HU')}</p>}
    </section>
  );
}
