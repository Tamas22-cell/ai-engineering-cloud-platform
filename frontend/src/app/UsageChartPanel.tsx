'use client';
import {useState} from 'react';
import {dailyUsagePoints, type UsageDay, type UsageMetric} from './usageChart.mjs';
const labels: Record<UsageMetric,string>={requests:'Requests',tokens:'Tokens',cost:'Estimated cost (USD)',coverage:'Pricing coverage (%)'};
export default function UsageChartPanel({days}:{days:UsageDay[]}) {
  const [metric,setMetric]=useState<UsageMetric>('tokens');
  const [limit,setLimit]=useState(30);
  const points=dailyUsagePoints(days,metric).slice(-limit);
  const available=points.filter(p=>p.value!==null);
  const peak=Math.max(0,...available.map(p=>p.value??0));
  const maximum=metric==='coverage'?100:peak||1;
  const format=(value:number|null)=>value===null?'Unavailable':metric==='cost'?new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:6}).format(value):metric==='coverage'?value.toFixed(1)+'%':value.toLocaleString();
  const [selected,setSelected]=useState<string|null>(null);
  const detail=points.find(p=>p.date===selected)??points[points.length-1];
  return <section className="space-y-4 rounded-xl border border-cyan-400/20 bg-white/[0.03] p-4 sm:p-5">
    <h3 className="text-lg font-semibold">Daily RAG usage</h3>
    <p className="text-xs text-slate-400">Authenticated API report · recorded UTC dates only. Each bar is a reported date, not a continuous calendar axis. Missing days are not invented. Cost is shown only when every request that day is priced.</p>
    <div className="flex flex-wrap gap-3">
      <label className="text-sm">Metric<select value={metric} onChange={e=>setMetric(e.target.value as UsageMetric)} className="ml-2 rounded bg-slate-800 p-2">{Object.entries(labels).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
      <label className="text-sm">Records<select value={limit} onChange={e=>setLimit(Number(e.target.value))} className="ml-2 rounded bg-slate-800 p-2"><option value={7}>Last 7 recorded dates</option><option value={14}>Last 14 recorded dates</option><option value={30}>Last 30 recorded dates</option></select></label>
    </div>
    {points.length===0?<p className="text-sm text-slate-400">No recorded usage.</p>:<>
      <div className="grid gap-2 sm:grid-cols-3 text-sm"><div className="rounded bg-black/20 p-3">Peak: <strong>{available.length?format(peak):'Unavailable'}</strong></div><div className="rounded bg-black/20 p-3">Available dates: <strong>{available.length}/{points.length}</strong></div><div className="rounded bg-black/20 p-3">Selected: <strong>{detail?.date} · {format(detail?.value??null)}</strong></div></div>
      <div className="overflow-x-auto">
        <div className="flex h-44 items-end gap-1 border-b border-white/20" style={{minWidth:Math.max(240,points.length*25)}}>
          {points.map(point=><button type="button" key={point.date} aria-pressed={detail?.date===point.date} aria-label={point.date+': '+format(point.value)} title={point.date+': '+format(point.value)} onClick={()=>setSelected(point.date)} className="relative flex h-full flex-1 items-end rounded-t hover:bg-white/10 focus-visible:outline focus-visible:outline-cyan-300"><span className={'block w-full rounded-t '+(point.value===null?'bg-slate-500':detail?.date===point.date?'bg-cyan-200':'bg-cyan-500')} style={{height:point.value===null?'5%':Math.max(1,point.value/maximum*100)+'%'}} /></button>)}
        </div>
        <div className="flex justify-between text-xs text-slate-400"><span>{points[0].date}</span><span>{points[points.length-1].date}</span></div>
      </div>
      <p className="text-xs text-slate-400">Select any bar for its exact value. Gray markers indicate unavailable data; zero values use a minimal marker.</p>
    </>}
  </section>;
}
