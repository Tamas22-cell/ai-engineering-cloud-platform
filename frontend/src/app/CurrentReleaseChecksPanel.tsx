'use client';
import {useEffect, useState} from 'react';

type Evidence = {
  ci: string;
  infrastructure: string;
  audit: string;
  secretScanning: string;
  releaseChecks: string;
  commit: string;
  checkedAt: string;
  completedAt: string | null;
  url: string;
  secretUrl: string | null;
  runtime?: {status:string;url:string|null;completedAt:string|null};
  gate?: {status:string;url:string|null;completedAt:string|null};
};
function stateLabel(status: string) {
  if (status === 'passed') return 'Passed';
  if (status === 'failed') return 'Failed';
  if (status === 'pending') return 'Pending';
  return 'Not verified';
}
export default function CurrentReleaseChecksPanel() {
  const [evidence, setEvidence] = useState<Evidence | null | undefined>(undefined);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 24000);
    async function load() {
      setEvidence(undefined);
      try {
        const response = await fetch('/api/readiness-ci', {cache:'no-store', signal:controller.signal});
        if (!response.ok) throw new Error('CI unavailable');
        const result = await response.json() as Evidence;
        if (!cancelled) setEvidence(result);
      } catch {
        if (!cancelled) setEvidence(null);
      } finally {clearTimeout(timeout);}
    }
    void load();
    return () => {cancelled = true; clearTimeout(timeout); controller.abort();};
  }, [revision]);
  const checks = evidence ? [
    ['All required CI jobs', evidence.ci],
    ['Infrastructure validation', evidence.infrastructure],
    ['Dependency audit', evidence.audit],
    ['Secret scanning', evidence.secretScanning],
    ['Kubernetes runtime (exact main SHA)', evidence.runtime?.status ?? 'not-verified'],
    ['Manual Release Gate (recorded run)', evidence.gate?.status ?? 'not-verified'],
  ] : [];
  return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-[#11151C] p-4 sm:p-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="text-lg font-semibold">Current main commit checks</h3>
      <button type="button" disabled={evidence === undefined} onClick={() => setRevision(v => v + 1)} className="rounded border border-cyan-400/40 px-3 py-1 text-xs disabled:opacity-50">Refresh evidence</button>
    </div>
    {evidence === undefined ? <p role="status" className="text-sm text-slate-400">Checking GitHub…</p> : evidence === null ? <p role="status" className="text-sm text-amber-300">Current commit evidence unavailable. Check GitHub Actions.</p> : <>
      <p role="status" className={evidence.releaseChecks === 'passed' ? 'text-emerald-300' : evidence.releaseChecks === 'failed' ? 'text-red-300' : 'text-amber-300'}>Automated release checks: {stateLabel(evidence.releaseChecks)}</p>
      <div className="grid gap-2 sm:grid-cols-2">{checks.map(([name, status]) => <div key={name} className="rounded bg-white/5 p-3"><p className="text-xs text-slate-400">{name}</p><p className={status === 'passed' ? 'text-emerald-300' : status === 'failed' ? 'text-red-300' : 'text-amber-300'}>{stateLabel(status)}</p></div>)}</div>
      <p className="break-all text-xs text-slate-400">Observed main SHA: {evidence.commit} · Checked: {new Date(evidence.checkedAt).toLocaleString('hu-HU')}</p>
      <div className="flex flex-wrap gap-3 text-xs"><a className="text-cyan-300 underline" href={evidence.url} target="_blank" rel="noopener noreferrer">CI evidence</a>{evidence.secretUrl && <a className="text-cyan-300 underline" href={evidence.secretUrl} target="_blank" rel="noopener noreferrer">Secret scanning evidence</a>}{evidence.runtime?.url && <a className="text-cyan-300 underline" href={evidence.runtime.url} target="_blank" rel="noopener noreferrer">Runtime evidence</a>}{evidence.gate?.url && <a className="text-cyan-300 underline" href={evidence.gate.url} target="_blank" rel="noopener noreferrer">Manual gate evidence</a>}</div>
      <p className="text-xs text-slate-400">The automated release checks summary covers normal CI and Secret Scanning only. Manual gate evidence is a historical run result for the observed SHA, not a fresh re-evaluation of every dependency workflow. {evidence.gate?.completedAt ? 'Gate completed: '+new Date(evidence.gate.completedAt).toLocaleString('hu-HU') : 'No completed manual gate recorded.'}</p>
    </>}
    <p className="text-xs text-slate-400">Cached GitHub snapshot (up to 60 seconds per upstream request). Passing automated checks does not verify deployment, operational readiness or approve a stable release.</p>
  </section>;
}
