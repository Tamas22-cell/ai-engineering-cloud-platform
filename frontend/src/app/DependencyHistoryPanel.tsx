'use client';
import {useState} from 'react';
import {dependencySummary,type DependencySample} from './dependencyHistory.mjs';
export default function DependencyHistoryPanel({history,onClear,disabled}:{history:readonly DependencySample[];onClear:()=>void;disabled:boolean}){
 const [limit,setLimit]=useState(10);
 const [selectedAt,setSelectedAt]=useState('');
 const samples=history.slice(-limit);
 const stats=dependencySummary(samples);
 const max=Math.max(1,...samples.map(s=>s.ms));
 const picked=samples.find(s=>s.at===selectedAt)??samples[samples.length-1];
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-black/20 p-4">
 <h4 className="font-semibold text-cyan-300">Dependency check history</h4>
 <div className="flex flex-wrap gap-3 text-sm"><label>Records<select value={limit} onChange={e=>setLimit(Number(e.target.value))} className="ml-1 rounded bg-slate-800 p-2">{[10,20,30].map(n=><option key={n}>{n}</option>)}</select></label><button type="button" disabled={disabled||!history.length} onClick={onClear} className="rounded border border-white/20 px-3 py-1 disabled:opacity-40">Clear history</button></div>
 <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 text-sm">{[['Valid responses',stats.successful+' / '+stats.total],['Redis connected',stats.redisConnected+' / '+stats.successful],['Langfuse configured',stats.langfuseConfigured+' / '+stats.successful],['P95 elapsed',stats.p95===null?'Unavailable':stats.p95.toFixed(1)+' ms']].map(([label,value])=><div key={label} className="rounded bg-white/5 p-3"><span className="block text-xs text-slate-400">{label}</span><strong>{value}</strong></div>)}</div>
 {picked&&<p role="status" className="text-xs text-cyan-200">Selected: {new Date(picked.at).toLocaleString()} · {picked.ms.toFixed(1)} ms · {picked.ok?'Redis '+picked.redis+' · Langfuse '+picked.langfuse:'Failed check'}</p>}
 {samples.length?<div className="overflow-x-auto"><div className="flex h-32 items-end gap-1 border-b border-white/15" style={{minWidth:Math.max(240,samples.length*22)}}>{samples.map((s,i)=><button type="button" aria-pressed={picked?.at===s.at} aria-label={'Check '+(i+1)+' '+s.ms.toFixed(1)+' ms'} onClick={()=>setSelectedAt(s.at)} key={i} title={new Date(s.at).toLocaleString()+' · '+s.ms.toFixed(1)+' ms · '+(s.ok?'Redis '+s.redis:'Failed')} className={'flex-1 rounded-t '+(picked?.at===s.at?'ring-2 ring-white ':'')+(s.ok?(s.redis==='connected'?'bg-cyan-400':'bg-amber-400'):'bg-red-400')} style={{height:Math.max(1,s.ms/max*100)+'%'}}/>)}</div><p className="mt-1 text-xs text-slate-400">Elapsed scale 0–{max.toFixed(1)} ms · cyan Redis connected, amber Redis disconnected, red failed check</p></div>:<p className="text-sm text-slate-400">Run a dependency check to collect a sample.</p>}
 <p className="text-xs text-slate-400">Manual checks in this browser session only. Elapsed time includes network and response parsing, including failed attempts. Configuration is not proof of trace delivery or n8n/MCP connectivity.</p>
 </section>;
}
