'use client';
import {useState} from 'react';
import {timingStats} from './adapterChart.mjs';
import {workflowStagePoints,type WorkflowChartRun} from './workflowChart.mjs';
export default function WorkflowStageChart({runs}:{runs:readonly WorkflowChartRun[]}){
 const [limit,setLimit]=useState(12);
 const [status,setStatus]=useState('all');
 const [stage,setStage]=useState('');
 const [selectedId,setSelectedId]=useState('');
 const data=workflowStagePoints(runs,limit,status);
 const chosen=data.stages.includes(stage)?stage:data.stages[0];
 const index=data.stages.indexOf(chosen);
 const values=data.rows.map(r=>({...r,value:index<0?null:r.values[index]}));
 const max=Math.max(1,...values.flatMap(r=>r.value===null?[]:[r.value]));
 const stats=timingStats(values.map(r=>r.value));
 const picked=values.find(r=>r.id===selectedId)??values[values.length-1];
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-black/20 p-4">
 <h4 className="font-semibold">Workflow stage timing history</h4>
 <div className="flex flex-wrap gap-2 text-sm"><label>Records<select value={limit} onChange={e=>setLimit(Number(e.target.value))} className="ml-1 rounded bg-slate-800 p-2">{[6,12,30].map(n=><option key={n}>{n}</option>)}</select></label><label>Status<select value={status} onChange={e=>setStatus(e.target.value)} className="ml-1 rounded bg-slate-800 p-2"><option value="all">All</option>{['success','failed','timeout'].map(s=><option key={s}>{s}</option>)}</select></label>{data.stages.length>0&&<label>Stage<select value={chosen} onChange={e=>setStage(e.target.value)} className="ml-1 max-w-full rounded bg-slate-800 p-2">{data.stages.map(s=><option key={s}>{s}</option>)}</select></label>}</div>
 {index>=0&&<div className="grid grid-cols-2 gap-2 sm:grid-cols-4 text-xs">{[['Median',stats.median],['P95',stats.p95],['Maximum',stats.max],['Missing',stats.missing]].map(([label,value])=><div key={label} className="rounded bg-white/5 p-2"><span className="block text-slate-400">{label}</span><strong>{typeof value==='number'?value.toFixed(label==='Missing'?0:2)+(label==='Missing'?'':' ms'):'Unavailable'}</strong></div>)}</div>}
 {picked&&index>=0&&<p role="status" className="text-xs text-cyan-200">Selected: {new Date(picked.at).toLocaleString()} · {picked.status} · {picked.value===null?'Unavailable':picked.value.toFixed(2)+' ms'}</p>}
 {index<0?<p className="text-xs text-slate-400">No stage timing records for this selection.</p>:<><div className="overflow-x-auto"><div className="flex h-36 items-end gap-1 border-b border-white/20" style={{minWidth:Math.max(240,values.length*20)}}>{values.map(r=><button type="button" aria-pressed={picked?.id===r.id} aria-label={'Run '+r.id+' '+(r.value??'unavailable')} onClick={()=>setSelectedId(r.id)} key={r.id} title={new Date(r.at).toLocaleString()+' · '+r.status+' · '+(r.value===null?'Unavailable':r.value.toFixed(2)+' ms')} className={'flex-1 rounded-t '+(picked?.id===r.id?'ring-2 ring-white ':'')+(r.value===null?'bg-slate-500':r.status==='success'?'bg-emerald-500':r.status==='timeout'?'bg-amber-400':'bg-red-400')} style={{height:r.value===null?'3%':Math.max(1,r.value/max*100)+'%'}}/>)}</div></div><p className="text-xs text-slate-400">Scale 0–{max.toFixed(2)} ms · {chosen}. Recorded order, not continuous time. Gray means unavailable; no missing durations are estimated.</p></>}
 </section>;
}
