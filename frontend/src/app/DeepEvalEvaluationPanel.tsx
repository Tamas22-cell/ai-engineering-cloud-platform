'use client';
import { useState, useRef } from 'react';
import DeepEvalScoreChart from './DeepEvalScoreChart';

const keys = ['faithfulness', 'answer_relevancy', 'hallucination'] as const;
type Metric = typeof keys[number];
type Scores = Record<Metric, number>;
// Owner-reported historical local benchmark; individual rows are unavailable.
const baseline: Scores = { faithfulness: 0.9166666666666666, answer_relevancy: 1.0, hallucination: 0.8333333333333334 };
type Report = { engine: string; engine_version: string; judge_model: string; sample_count: number; metrics: Scores; results: { user_input: string; metrics: Scores }[] };
function scores(value: unknown): Scores {
  if (!value || typeof value !== 'object') throw new Error('Missing metrics');
  const obj = value as Record<string, unknown>;
  for (const key of keys) {
    const v = obj[key];
    if (typeof v !== 'number' || !Number.isFinite(v) || v < 0 || v > 1) throw new Error('Invalid metric: ' + key);
  }
  return obj as Scores;
}
export function parseDeepEvalReport(value: unknown): Report {
  if (!value || typeof value !== 'object') throw new Error('Invalid report');
  const r = value as Report;
  if (r.engine !== 'deepeval' || typeof r.engine_version !== 'string' || !r.engine_version.trim() || typeof r.judge_model !== 'string' || !r.judge_model.trim()) throw new Error('Missing DeepEval metadata');
  if (!Number.isInteger(r.sample_count) || r.sample_count < 1 || r.sample_count > 10000 || !Array.isArray(r.results) || r.results.length !== r.sample_count) throw new Error('Invalid sample count');
  scores(r.metrics);
  for (const row of r.results) {
    if (!row || typeof row.user_input !== 'string' || !row.user_input.trim()) throw new Error('Invalid question');
    scores(row.metrics);
  }
  for (const key of keys) {
    const mean = r.results.reduce((sum, row) => sum + row.metrics[key], 0) / r.sample_count;
    if (Math.abs(mean - r.metrics[key]) > 1e-6) throw new Error('Aggregate mismatch: ' + key);
  }
  return r;
}
export default function DeepEvalEvaluationPanel() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState('');
  const requestId = useRef(0);
  async function load(file: File | undefined) {
    const id = ++requestId.current;
    setReport(null); setError('');
    if (!file) return;
    try {
      if (file.size > 2 * 1024 * 1024) throw new Error('Report exceeds 2 MB');
      const parsed = parseDeepEvalReport(JSON.parse(await file.text()));
      if (id === requestId.current) setReport(parsed);
    } catch (e) {
      if (id === requestId.current) setError(e instanceof Error ? e.message : 'Invalid report');
    }
  }
  return <section className="rounded-xl border border-cyan-500/20 bg-white/5 p-5 space-y-3">
    <h3 className="font-semibold text-cyan-300">DeepEval Evaluation Lab</h3>
    <p className="text-sm text-slate-400">Recorded local benchmark by default. Optional JSON import stays in the browser. Hallucination score direction depends on the installed DeepEval version; the recorded run uses higher-is-better semantics.</p>
    <label className="block text-sm">DeepEval report (JSON)<input type="file" accept=".json,application/json" className="mt-2 block w-full text-sm" onChange={e => { void load(e.target.files?.[0]); }} /></label>
    <DeepEvalScoreChart scores={report?.metrics ?? baseline} questions={report?.results} imported={report!==null} />
    {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
    {!report && <div className="space-y-3">
      <p className="text-sm font-semibold">Recorded local benchmark · 2026-12-11</p>
      <p className="text-xs text-slate-300">DeepEval · Ollama · Qwen2.5:7b · 6 samples</p>
      <div className="grid gap-3 sm:grid-cols-3">{keys.map(key => <div key={key} className="rounded-lg bg-black/30 p-3"><p className="text-xs text-slate-400">{key === 'hallucination' ? 'Hallucination compliance (higher is better)' : key.replaceAll('_', ' ')}</p><p className="text-xl font-semibold text-cyan-200">{(baseline[key]*100).toFixed(2)}%</p></div>)}</div>
      <p className="text-xs text-amber-200">Owner-reported historical aggregate scores, not live telemetry. Full report and individual results are not independently verified. Small benchmark only.</p>
    </div>}
    {report && <>
      <p className="text-xs text-slate-300">DeepEval {report.engine_version} · Judge: {report.judge_model} · {report.sample_count} samples</p>
      <div className="grid gap-3 sm:grid-cols-3">{keys.map(key => <div key={key} className="rounded-lg bg-black/30 p-3"><p className="text-xs text-slate-400 capitalize">{key.replaceAll('_', ' ')}</p><p className="text-xl font-semibold text-cyan-200">{(report.metrics[key]*100).toFixed(1)}%</p></div>)}</div>
      <details className="text-sm"><summary className="cursor-pointer">Per-question scores</summary><div className="max-h-80 overflow-auto">{report.results.map((row, i) => <div key={i} className="border-t border-white/10 py-2"><p>{row.user_input}</p><p className="text-xs text-slate-400">{keys.map(key => key + ': ' + row.metrics[key].toFixed(3)).join(' · ')}</p></div>)}</div></details>
      <p className="text-xs text-amber-200">Imported scores are not independently verified. Check the report's DeepEval version before interpreting hallucination direction.</p>
    </>}
  </section>;
}
