'use client';
import {useState} from 'react';
import {ciSummary,ciFilter,type CiChartRun} from './ciChart.mjs';
type Run=CiChartRun&{id:number;name:string;head_sha:string;created_at:string;html_url:string};
export function CiRunChart({runs}:{runs:readonly Run[]}){
 const [event,setEvent]=useState('all');
 const [branch,setBranch]=useState('all');
 const events=[...new Set(runs.flatMap(r=>r.event?[r.event]:[]))].sort();
 const branches=[...new Set(runs.flatMap(r=>r.head_branch?[r.head_branch]:[]))].sort();
 const chosenEvent=events.includes(event)?event:'all';
 const chosenBranch=branches.includes(branch)?branch:'all';
 const filtered=ciFilter(runs,chosenEvent,chosenBranch);
 const s=ciSummary(filtered);
 const series=[{label:'Successful',count:s.success,color:'bg-emerald-500'},{label:'Failed',count:s.failure,color:'bg-red-400'},{label:'Not completed',count:s.pending,color:'bg-cyan-500'},{label:'Other completed',count:s.other,color:'bg-slate-500'}];
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-black/20 p-4">
  <h4 className="font-semibold">CI outcome distribution</h4>
  <div className="flex flex-wrap gap-3 text-sm"><label>Event<select value={chosenEvent} onChange={e=>setEvent(e.target.value)} className="ml-1 rounded bg-slate-800 p-2"><option value="all">All</option>{events.map(x=><option key={x}>{x}</option>)}</select></label><label>Branch<select value={chosenBranch} onChange={e=>setBranch(e.target.value)} className="ml-1 max-w-full rounded bg-slate-800 p-2"><option value="all">All</option>{branches.map(x=><option key={x}>{x}</option>)}</select></label></div>
  <p className="text-sm">Selected: {s.total} · Completed success share: <strong>{s.successRate===null?'Unavailable':s.successRate.toFixed(1)+'%'}</strong></p>
  {s.total>0&&<div role="img" aria-label={series.map(x=>x.label+': '+x.count).join(', ')} className="flex h-5 overflow-hidden rounded bg-slate-800">{series.map(x=><div key={x.label} className={x.color} style={{width:x.count/s.total*100+'%'}}/>)}</div>}
  <div className="grid grid-cols-2 gap-2 text-sm">{series.map(x=><div key={x.label} className="flex items-center gap-2"><span className={'h-2 w-2 rounded '+x.color}/>{x.label}: {x.count}</div>)}</div>
  {filtered.slice(0,5).map(r=><div key={r.id} className="flex flex-wrap justify-between gap-2 border-t border-white/10 py-2 text-xs"><a href={'https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/'+r.id} target="_blank" rel="noopener noreferrer" className="text-cyan-300 underline">{r.name} · {r.head_sha.slice(0,7)}</a><span>{r.conclusion??r.status} · {new Date(r.created_at).toLocaleString()}</span></div>)}
  <p className="text-xs text-slate-400">Latest fetched GitHub workflow records only. Other completed includes cancelled/skipped/neutral outcomes. Success share uses all completed selected runs; not deployment availability.</p>
 </section>;
}
export function ServiceDependencyChart({api,db,redis,langfuse}:{api:string;db:string;redis:string;langfuse:string}){
 const nodes=[{label:'Frontend',detail:'Page loaded',tone:'neutral'},{label:'FastAPI',detail:api,tone:api==='online'?'good':api==='unreachable'?'bad':'neutral'},{label:'PostgreSQL',detail:db,tone:db==='Connected'?'good':db==='Not ready'?'bad':'neutral'},{label:'Redis',detail:redis,tone:redis==='Connected'?'good':redis==='Disconnected'?'bad':'neutral'},{label:'Langfuse',detail:langfuse,tone:langfuse.startsWith('Verified')?'good':'neutral'}];
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-black/20 p-4"><h3 className="font-semibold">Service dependency map</h3><div className="mx-auto max-w-xs rounded border border-white/15 p-3 text-center text-sm">{nodes[0].label} · {nodes[0].detail}</div><div className="text-center text-cyan-300" aria-hidden="true">↓</div>{nodes.slice(1,2).map(n=><div key={n.label} className={'mx-auto max-w-xs rounded border p-3 text-center text-sm '+(n.tone==='good'?'border-emerald-500/50':n.tone==='bad'?'border-red-500/50':'border-slate-500')}>{n.label} · {n.detail}</div>)}<div className="text-center text-cyan-300" aria-hidden="true">↓</div><div className="grid gap-2 sm:grid-cols-3">{nodes.slice(2).map(n=><div key={n.label} className={'rounded border p-3 text-sm '+(n.tone==='good'?'border-emerald-500/50':n.tone==='bad'?'border-red-500/50':'border-slate-500')}><strong>{n.label}</strong><p className="mt-1 break-words text-xs">{n.detail}</p></div>)}</div><p className="text-xs text-slate-400">Existing service checks; gray means unverified, configuration-only or unavailable. Connections show logical architecture, not network traces or uptime guarantees.</p></section>;
}
