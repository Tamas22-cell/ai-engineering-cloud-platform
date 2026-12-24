'use client';
import { useState, useRef } from 'react';
import { parseEvaluationReport } from './evaluationReport.mjs';
import RagasScoreChart from './RagasScoreChart';

const keys = ['faithfulness', 'context_precision', 'context_recall'] as const;
type Metric = typeof keys[number];
type Scores = Record<Metric, number>;
// Historical aggregate values transcribed from the owner's local terminal run.
// Full per-question report was not supplied; do not fabricate individual scores.
const baseline: Scores = { faithfulness: 0.9166666666666666, context_precision: 0.6666666666, context_recall: 0.9166666666666666 };
type Report = { engine: string; engine_version: string; judge_model: string; sample_count: number; metrics: Scores; results: { user_input: string; metrics: Scores }[] };
export function parseRagasReport(value: unknown): Report {
  return parseEvaluationReport(value, 'ragas', keys);
}
export default function RagasEvaluationPanel() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState('');
  const requestId = useRef(0);
  async function load(file: File | undefined) {
    const id = ++requestId.current;
    setReport(null); setError('');
    if (!file) return;
    try {
      if (file.size > 2 * 1024 * 1024) throw new Error('Report exceeds 2 MB');
      const parsed = parseRagasReport(JSON.parse(await file.text()));
      if (id === requestId.current) setReport(parsed);
    } catch (e) {
      if (id === requestId.current) setError(e instanceof Error ? e.message : 'Invalid report');
    }
  }
  return <section className="rounded-xl border border-cyan-500/20 bg-white/5 p-5 space-y-3">
    <h3 className="font-semibold text-cyan-300">Ragas Evaluation Lab</h3>
    <p className="text-sm text-slate-400">Historical local benchmark shown by default. Import a new JSON report optionally; imported files stay in the browser.</p>
    <label className="block text-sm">Ragas report (JSON)<input type="file" accept=".json,application/json" className="mt-2 block w-full text-sm" onChange={e => { void load(e.target.files?.[0]); }} /></label>
    <RagasScoreChart baseline={baseline} current={report?.metrics} questions={report?.results} />
    {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
    {!report && <div className="space-y-3">
      <p className="text-sm font-semibold text-slate-200">Recorded local benchmark · 2026-12-11</p>
      <p className="text-xs text-slate-300">Ragas 0.4.4 · Ollama · Qwen2.5:7b · 6 samples</p>
      <div className="grid gap-3 sm:grid-cols-3">{keys.map(key => <div key={key} className="rounded-lg bg-black/30 p-3"><p className="text-xs text-slate-400 capitalize">{key.replaceAll('_', ' ')}</p><p className="text-xl font-semibold text-cyan-200">{(baseline[key]*100).toFixed(2)}%</p></div>)}</div>
      <p className="text-xs text-amber-200">Historical aggregate scores reported by the project owner from a local run. Not live telemetry or independently verified; full per-question report unavailable. Six samples do not establish general model reliability.</p>
    </div>}
    {report && <>
      <p className="text-xs text-slate-300">Ragas {report.engine_version} · Judge: {report.judge_model} · {report.sample_count} samples</p>
      <div className="grid gap-3 sm:grid-cols-3">{keys.map(key => <div key={key} className="rounded-lg bg-black/30 p-3"><p className="text-xs text-slate-400 capitalize">{key.replaceAll('_', ' ')}</p><p className="text-xl font-semibold text-cyan-200">{(report.metrics[key]*100).toFixed(1)}%</p></div>)}</div>
      <details className="text-sm"><summary className="cursor-pointer">Per-question scores</summary><div className="max-h-80 overflow-auto">{report.results.map((row, i) => <div key={i} className="border-t border-white/10 py-2"><p>{row.user_input}</p><p className="text-xs text-slate-400">{keys.map(key => key + ': ' + row.metrics[key].toFixed(3)).join(' · ')}</p></div>)}</div></details>
      <p className="text-xs text-amber-200">Imported scores are not independently verified and do not establish general model reliability.</p>
    </>}
  </section>;
}
