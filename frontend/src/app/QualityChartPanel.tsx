'use client';
import { useRef, useState } from 'react';
import { qualityRows, type QualityRow } from './qualityChart.mjs';

const recorded = qualityRows({metrics:[{metric:'recall_at_k',value:1},{metric:'mrr_at_k',value:1}]});
const labels: Record<string,string> = {recall_at_k:'Recall@k',mrr_at_k:'MRR@k',faithfulness:'Faithfulness',context_precision:'Context precision',context_recall:'Context recall'};
const percent = (n: number) => (n * 100).toFixed(1) + '%';

export default function QualityChartPanel() {
  const [rows,setRows] = useState<QualityRow[]>(recorded);
  const [source,setSource] = useState('Recorded retrieval · 2026-12-20');
  const [filter,setFilter] = useState('all');
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const request = useRef(0);
  const visible = rows.filter(r => filter === 'all' || (filter === 'attention' ? r.status !== 'pass' : r.status === 'pass'));
  const passing = rows.filter(r => r.status === 'pass').length;
  const failing = rows.filter(r => r.status === 'fail').length;
  const missing = rows.length - passing - failing;
  async function load(file: File) {
    const id = ++request.current;
    setError(''); setBusy(true);
    try {
      if (file.size > 1024 * 1024) throw new Error('Maximum report size is 1 MiB.');
      const parsed = qualityRows(JSON.parse((await file.text()).replace(/^\uFEFF/, '')));
      if (request.current === id) { setRows(parsed); setSource('Local import: ' + file.name); }
    } catch (e) {
      if (request.current === id) setError(e instanceof Error ? e.message : 'Invalid report');
    } finally { if (request.current === id) setBusy(false); }
  }
  return <section className="space-y-4 rounded-xl border border-cyan-400/20 bg-[#11151C] p-4 sm:p-5">
    <h3 className="text-lg font-semibold">Quality metrics · threshold comparison</h3>
    <p className="break-all text-xs text-slate-400">{source}. Local inspection only; imported scores are not independently verified. Thresholds use the current dashboard policy, not imported pass flags.</p>
    <div className="grid grid-cols-3 gap-2 text-sm"><div className="rounded-lg bg-emerald-500/10 p-3">Pass <strong className="block text-xl text-emerald-300">{passing}</strong></div><div className="rounded-lg bg-red-500/10 p-3">Fail <strong className="block text-xl text-red-300">{failing}</strong></div><div className="rounded-lg bg-white/5 p-3">Not measured <strong className="block text-xl">{missing}</strong></div></div>
    <div className="flex flex-wrap items-end gap-3">
      <label className="min-w-0 text-sm">Import quality gate JSON<input type="file" accept=".json,application/json" disabled={busy} className="mt-1 block max-w-full text-xs" onChange={e=>{const file=e.target.files?.[0];e.target.value='';if(file)void load(file);}} /></label>
      <button type="button" className="rounded border border-white/20 px-3 py-2 text-sm" onClick={()=>{request.current++;setBusy(false);setRows(recorded);setSource('Recorded retrieval · 2026-12-20');setError('');setFilter('all');}}>Reset</button>
      <label className="text-sm">Filter<select className="ml-2 rounded bg-slate-800 p-2" value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All</option><option value="attention">Needs attention</option><option value="pass">Passing</option></select></label>
    </div>
    {busy && <p role="status">Reading report…</p>}{error && <p role="alert" className="text-sm text-red-300">{error} — previous results retained.</p>}
    <div className="space-y-4">{visible.map(row=><div key={row.metric}>
      <div className="flex flex-wrap justify-between gap-1 text-sm"><span>{labels[row.metric]}</span><span>{row.value===null?'Not measured':percent(row.value)} · target {percent(row.threshold)}</span></div>
      <div role="img" aria-label={labels[row.metric]+': '+(row.value===null?'not measured':percent(row.value))+', target '+percent(row.threshold)} className="relative mt-2 h-5 rounded bg-slate-800">
        {row.value!==null && <div className={'h-full rounded '+(row.status==='pass'?'bg-emerald-500':'bg-red-400')} style={{width:percent(row.value)}} />}
        <div className="absolute inset-y-0 w-0.5 bg-amber-300" style={{left:percent(row.threshold)}} />
      </div>
    </div>)}</div>
    {visible.length===0 && <p className="text-sm text-slate-400">No matching metrics.</p>}
    <div className="flex justify-between text-xs text-slate-400"><span>0%</span><span>50%</span><span>100%</span></div>
    <p className="text-xs text-slate-400">Amber marker = minimum threshold. Missing results are not zero scores. No production release approval is implied.</p>
  </section>;
}
