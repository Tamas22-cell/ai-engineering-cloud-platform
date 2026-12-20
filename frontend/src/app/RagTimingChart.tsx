'use client';
import {useState} from 'react';
import {ragStageSummary,tokenBreakdown} from './ragTiming.mjs';
type Props={timings?:Record<string,number>;usage?:{input_tokens?:number;output_tokens?:number;total_tokens?:number};verified?:boolean};
export default function RagTimingChart({timings,usage,verified}:Props){
 const [mode,setMode]=useState('ms');
 const result=ragStageSummary(timings);
 const tokens=tokenBreakdown(usage);
 const max=Math.max(1,...result.rows.map(r=>r.ms??0));
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-black/20 p-4">
 <h4 className="font-semibold text-cyan-300">RAG execution breakdown</h4>
 <div className="flex flex-wrap gap-2 text-sm"><label>Metric<select value={mode} onChange={e=>setMode(e.target.value)} className="ml-1 rounded bg-slate-800 p-2"><option value="ms">Stage elapsed (ms)</option><option value="share">Share of measured stage sum</option></select></label></div>
 <div className="grid gap-2 sm:grid-cols-3 text-xs"><div className="rounded bg-white/5 p-3">Measured stages: <strong>{result.measured}/4</strong></div><div className="rounded bg-white/5 p-3">Measured sum: <strong>{result.total===null?'Unavailable':result.total.toFixed(1)+' ms'}</strong></div><div className="rounded bg-white/5 p-3">Slowest: <strong>{result.slowest.join(', ')||'Unavailable'}</strong></div></div>
 {result.rows.map(r=>{const value=mode==='ms'?r.ms:r.share;return <div key={r.label}><div className="flex justify-between gap-2 text-sm"><span>{r.label}</span><strong>{value===null?'Unavailable':value.toFixed(1)+(mode==='ms'?' ms':'%')}</strong></div><div role="img" aria-label={r.label+': '+(value===null?'unavailable':value.toFixed(1)+(mode==='ms'?' ms':'%'))} className="mt-1 h-3 rounded bg-slate-800"><div className={'h-full rounded '+(result.slowest.includes(r.label)?'bg-amber-400':'bg-cyan-500')} style={{width:value===null?'0%':(mode==='ms'?value/max*100:value)+'%'}}/></div></div>;})}
 <p className="text-xs text-slate-400">Sum of available stage timings is not necessarily end-to-end wall time. Missing values are not zero. Source verification: {verified===true?'Reported verified':verified===false?'Reported unverified':'Not reported'}.</p>
 {usage&&<div className="space-y-2 border-t border-white/10 pt-3"><h5 className="font-semibold text-sm">Reported token usage</h5><p className="text-sm">Input: {tokens.input??'Unavailable'} · Output: {tokens.output??'Unavailable'} · Total: {tokens.total??'Unavailable'}</p>{tokens.consistent===true&&tokens.total!==null&&tokens.total>0&&<div role="img" aria-label={'Input '+tokens.input+' tokens, output '+tokens.output+' tokens'} className="flex h-4 overflow-hidden rounded bg-slate-800"><div className="bg-cyan-400" style={{width:(tokens.input??0)/tokens.total*100+'%'}}/><div className="bg-violet-400" style={{width:(tokens.output??0)/tokens.total*100+'%'}}/></div>}{tokens.consistent===false&&<p className="text-xs text-amber-300">Reported token counts do not reconcile; composition not plotted.</p>}<p className="text-xs text-slate-400">Cyan: input · violet: output. No unreported usage estimated.</p></div>}
 </section>;
}
