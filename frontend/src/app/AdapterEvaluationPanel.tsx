'use client';

import { useState } from 'react';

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
  evaluation_performed_by_this_module: boolean;
};

function isReport(value: unknown): value is AdapterReport {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const r = value as Record<string, unknown>;
  return r.schema_version === 1 && r.type === 'adapter_evaluation_record'
    && ['base_model_id', 'training_dataset_id', 'evaluation_dataset_id', 'method', 'evaluator_id']
      .every(key => typeof r[key] === 'string' && (r[key] as string).length > 0)
    && typeof r.report_sha256 === 'string' && /^[a-f0-9]{64}$/.test(r.report_sha256)
    && typeof r.evaluation_performed_by_this_module === 'boolean'
    && !!r.metrics && typeof r.metrics === 'object' && !Array.isArray(r.metrics)
    && Object.keys(r.metrics as object).length > 0
    && Object.values(r.metrics as Record<string, unknown>)
      .every(metric => typeof metric === 'number' && Number.isFinite(metric));
}

export default function AdapterEvaluationPanel() {
  const [reports, setReports] = useState<AdapterReport[]>([]);
  const [error, setError] = useState('');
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
  return <section className="space-y-3 rounded-lg border border-cyan-400/20 bg-black/20 p-3">
    <h4 className="text-sm font-semibold">LoRA / QLoRA Evaluation Lab</h4>
    <p className="text-xs text-slate-400">Import GPU worker evaluation JSON reports for local comparison. Files stay in this browser session; no server upload or model deployment. Schema is checked, but cryptographic integrity is not verified here.</p>
    <label className="block text-xs text-slate-300">Evaluation report (.json)
      <input type="file" accept=".json,application/json" onChange={event => void importReport(event.target.files?.[0])} className="mt-2 block w-full text-sm" />
    </label>
    {error && <p role="alert" className="text-xs text-red-300">{error}</p>}
    {reports.length > 0 && <>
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
