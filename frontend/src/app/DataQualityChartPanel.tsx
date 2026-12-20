'use client';
import {useState} from 'react';
import {columnQuality,qualitySummary,type DataProfile,type DataMetric} from './dataQualityChart.mjs';
const labels:Record<DataMetric,string>={missing:'Missing cells',complete:'Completeness',unique:'Distinct nonblank values'};
const pct=(value:number|null)=>value===null?'Unavailable':value.toFixed(1)+'%';
export default function DataQualityChartPanel({profile}:{profile:DataProfile}){
 const [metric,setMetric]=useState<DataMetric>('missing');
 const [order,setOrder]=useState<'worst'|'source'>('worst');
 const [query,setQuery]=useState('');
 const [page,setPage]=useState(0);
 const summary=qualitySummary(profile);
 const rows=columnQuality(profile,metric,order).filter(c=>c.name.toLowerCase().includes(query.toLowerCase()));
 const lastPage=Math.max(0,Math.ceil(rows.length/12)-1);
 const currentPage=Math.min(page,lastPage);
 return <section className="space-y-4 rounded-xl border border-cyan-400/20 bg-white/5 p-4 sm:p-5">
  <h3 className="text-lg font-semibold">Data quality visualization</h3>
  <div className="grid gap-3 sm:grid-cols-3 text-sm">
   <div className="rounded-lg bg-black/20 p-3">Completeness<strong className="block text-xl text-cyan-300">{pct(summary.completeness)}</strong><span className="text-xs text-slate-400">{summary.total-summary.missing}/{summary.total} cells</span></div>
   <div className="rounded-lg bg-black/20 p-3">Missing cells<strong className="block text-xl text-amber-300">{summary.missing}</strong></div>
   <div className="rounded-lg bg-black/20 p-3">Duplicate row rate<strong className="block text-xl">{pct(summary.duplicateRate)}</strong></div>
  </div>
  <div className="flex flex-wrap gap-3 text-sm">
   <label>Metric<select value={metric} onChange={e=>{setMetric(e.target.value as DataMetric);setPage(0);}} className="ml-1 rounded bg-slate-800 p-2">{Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
   <label>Order<select value={order} onChange={e=>{setOrder(e.target.value as 'worst'|'source');setPage(0);}} className="ml-1 rounded bg-slate-800 p-2"><option value="worst">High missing / low completeness or distinctness</option><option value="source">CSV order</option></select></label>
   <label className="w-full">Find column<input value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}} className="mt-1 block w-full rounded border border-white/15 bg-slate-900 p-2" placeholder="Column name"/></label>
  </div>
  {rows.slice(currentPage*12,currentPage*12+12).map(c=><div key={c.name} className="space-y-1">
   <div className="flex justify-between gap-2 text-sm"><span className="break-all">{c.name}</span><strong>{pct(c.value)}</strong></div>
   <div role="img" aria-label={c.name+' '+labels[metric]+': '+pct(c.value)} className="h-4 rounded bg-slate-800">{c.value!==null&&<div className={'h-full rounded '+(metric==='missing'?'bg-amber-400':'bg-cyan-400')} style={{width:c.value+'%'}}/>}</div>
  </div>)}
  {!rows.length&&<p className="text-sm text-slate-400">No matching columns.</p>}
  {rows.length>12&&<div className="flex flex-wrap items-center gap-3 text-sm"><button type="button" disabled={currentPage===0} onClick={()=>setPage(currentPage-1)} className="rounded border border-white/20 px-3 py-1 disabled:opacity-40">Previous</button><span>{currentPage+1}/{lastPage+1}</span><button type="button" disabled={currentPage===lastPage} onClick={()=>setPage(currentPage+1)} className="rounded border border-white/20 px-3 py-1 disabled:opacity-40">Next</button></div>}
  <p className="text-xs text-slate-400">Scale 0–100%. Distinctness divides distinct trimmed nonblank values by nonblank cells; repeated categories can be valid. Duplicate row rate counts excess identical raw rows. CSV stays in this browser.</p>
 </section>;
}
