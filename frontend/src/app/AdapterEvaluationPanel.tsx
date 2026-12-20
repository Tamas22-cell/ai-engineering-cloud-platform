'use client';

import { useState, type Dispatch, type SetStateAction } from 'react';
import AdapterComparisonChart from './AdapterComparisonChart';
type Auth = { access_token: string; refresh_token: string };
type Run = { id: string; status: string; dataset_version: string | null };

type AdapterReport = {
  schema_version: number;
  type: string;
  base_model_id: string;
  training_dataset_id: string;
  evaluation_dataset_id: string;
  method: string;
  evaluator_id: string;
  metrics: Record<string, number>;
  report_sha256: string;
  adapter_manifest_sha256: string;
  evaluation_performed_by_this_module: boolean;
};

function isReport(value: unknown): value is AdapterReport {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const r = value as Record<string, unknown>;
  return r.schema_version === 1 && r.type === 'adapter_evaluation_record'
    && ['base_model_id', 'training_dataset_id', 'evaluation_dataset_id', 'method', 'evaluator_id']
      .every(key => typeof r[key] === 'string' && (r[key] as string).length > 0)
    && typeof r.report_sha256 === 'string' && /^[a-f0-9]{64}$/.test(r.report_sha256)
    && typeof r.adapter_manifest_sha256 === 'string' && /^[a-f0-9]{64}$/.test(r.adapter_manifest_sha256)
    && typeof r.evaluation_performed_by_this_module === 'boolean'
    && !!r.metrics && typeof r.metrics === 'object' && !Array.isArray(r.metrics)
    && Object.keys(r.metrics as object).length > 0
    && Object.values(r.metrics as Record<string, unknown>)
      .every(metric => typeof metric === 'number' && Number.isFinite(metric));
}

export default function AdapterEvaluationPanel({ auth, runs, setAuth }: { auth: Auth | null; runs: Run[]; setAuth: Dispatch<SetStateAction<Auth | null>> }) {
  const [reports, setReports] = useState<AdapterReport[]>([]);
  const [error, setError] = useState('');
  const [targetRun, setTargetRun] = useState('');
  const [importBusy, setImportBusy] = useState(false);
  const [importStatus, setImportStatus] = useState('');
  async function importReport(file?: File) {
    if (!file) return;
    setError('');
    try {
      if (file.size > 200_000) throw new Error('Report must be 200 KB or smaller.');
      const parsed: unknown = JSON.parse(await file.text());
      if (!isReport(parsed)) throw new Error('Invalid adapter evaluation report schema.');
      setReports(previous => [parsed, ...previous.filter(r => r.report_sha256 !== parsed.report_sha256)].slice(0, 20));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Report import failed.');
    }
  }

  async function saveToExperiment(report: AdapterReport) {
    if (!auth || !targetRun || importBusy) return;
    setImportBusy(true); setImportStatus(''); setError('');
    try {
      const API = '/backend';
      const endpoint = API + '/mlops/experiments/runs/' + encodeURIComponent(targetRun) + '/adapter-evaluation';
      const send = (token: string) => fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
        body: JSON.stringify(report),
      });
      let response = await send(auth.access_token);
      if (response.status === 401) {
        const refresh = await fetch(API + '/auth/refresh', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: auth.refresh_token }),
        });
        if (!refresh.ok) throw new Error('Session refresh failed. Sign in again.');
        const tokens = await refresh.json() as Auth;
        setAuth(previous => previous?.refresh_token === auth.refresh_token ? tokens : previous);
        response = await send(tokens.access_token);
      }
      if (!response.ok) {
        const body = await response.json().catch(() => null) as { detail?: string } | null;
        throw new Error(body?.detail || 'Import HTTP ' + response.status);
      }
      setImportStatus('Metrics saved. External report authenticity is not verified.');
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Import failed'); }
    finally { setImportBusy(false); }
  }
  return <section className="space-y-3 rounded-lg border border-cyan-400/20 bg-black/20 p-3">
    <h4 className="text-sm font-semibold">LoRA / QLoRA Evaluation Lab</h4>
    <p className="text-xs text-slate-400">Import GPU worker evaluation JSON reports for local comparison. Reports stay in this browser session unless you explicitly save selected metrics and provenance to an experiment. No model deployment. Schema is checked, but cryptographic integrity is not verified here.</p>
    <div className="space-y-2 rounded-lg border border-cyan-400/20 bg-white/5 p-3">
      <h5 className="text-sm font-semibold text-cyan-200">Recorded QLoRA GPU benchmark · 2026-12-11</h5>
      <p className="text-xs text-slate-300">Qwen/Qwen2.5-0.5B · RTX 3060 · NF4 4-bit · 4 training rows · 1 optimization step</p>
      <div className="grid gap-2 sm:grid-cols-3">
        <div className="rounded bg-black/30 p-2"><p className="text-xs text-slate-400">Training runtime</p><p className="font-semibold">4.225 s</p></div>
        <div className="rounded bg-black/30 p-2"><p className="text-xs text-slate-400">Training loss</p><p className="font-semibold">3.7169</p></div>
        <div className="rounded bg-black/30 p-2"><p className="text-xs text-slate-400">Held-out exact match</p><p className="font-semibold">0% / 2 samples</p></div>
      </div>
      <p className="text-xs text-slate-300">Local training completed; adapter manifest and evaluation report generated (report daa32285…).</p>
      <p className="text-xs text-amber-200">Owner-reported historical smoke test, not independently verified or stored as a QLoRA experiment in PostgreSQL. Training loss is not evaluation accuracy. No production model deployment.</p>
    </div>
    <label className="block text-xs text-slate-300">Evaluation report (.json)
      <input type="file" accept=".json,application/json" onChange={event => void importReport(event.target.files?.[0])} className="mt-2 block w-full text-sm" />
    </label>
    {error && <p role="alert" className="text-xs text-red-300">{error}</p>}
    {auth && runs.some(run => run.status === 'running') && <div className="space-y-2 rounded border border-white/10 p-2 text-xs">
      <label className="block">Import metrics into running experiment
        <select aria-label="Adapter evaluation target run" value={targetRun} onChange={event => setTargetRun(event.target.value)} className="mt-1 w-full rounded bg-[#11151C] p-2">
          <option value="">Select matching evaluation dataset run</option>
          {runs.filter(run => run.status === 'running').map(run => <option key={run.id} value={run.id}>{run.id.slice(0, 12)} · {run.dataset_version || 'dataset not set'}</option>)}
        </select>
      </label>
      <p className="text-amber-200">Run dataset version must match report evaluation dataset ID. Metrics are external and unverified.</p>
      {reports.map(report => <button key={report.report_sha256} type="button" disabled={!targetRun || importBusy || runs.find(run => run.id === targetRun)?.dataset_version !== report.evaluation_dataset_id || !report.evaluation_performed_by_this_module} onClick={() => void saveToExperiment(report)} className="mr-2 rounded border border-cyan-400/40 px-2 py-1 text-cyan-200 disabled:opacity-40">Save {report.method} metrics · {report.report_sha256.slice(0, 8)}</button>)}

    </div>}

    {importStatus && <p role="status" className="text-emerald-300">{importStatus}</p>}
    {reports.length > 0 && <>
      <AdapterComparisonChart reports={reports} />
      <button type="button" onClick={() => setReports([])} className="rounded border border-white/20 px-2 py-1 text-xs">Clear imported reports</button>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead><tr className="border-b border-white/10"><th className="p-2">Base model</th><th className="p-2">Method</th><th className="p-2">Eval dataset</th><th className="p-2">Evaluator</th><th className="p-2">Held-out metrics</th></tr></thead>
          <tbody>{reports.map(report => <tr key={report.report_sha256} className="border-b border-white/5">
            <td className="p-2">{report.base_model_id}</td>
            <td className="p-2">{report.method}</td>
            <td className="p-2">{report.evaluation_dataset_id}</td>
            <td className="p-2">{report.evaluator_id}</td>
            <td className="p-2">{Object.entries(report.metrics).map(([name, value]) => `${name}: ${value.toFixed(4)}`).join(' · ')}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <p className="text-xs text-amber-200">Compare scores only when evaluation dataset, evaluator and metric definitions match. Imported values are not independently validated.</p>
    </>}
  </section>;
}
