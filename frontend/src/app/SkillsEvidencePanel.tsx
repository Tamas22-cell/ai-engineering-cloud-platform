'use client';
import {useState} from 'react';
type Item={name:string;detail:string;status:string;page:string};
export default function SkillsEvidencePanel({items,onNavigate}:{items:readonly Item[];onNavigate:(page:string)=>void}){
 const [query,setQuery]=useState('');
 const [status,setStatus]=useState('all');
 const statuses=[...new Set(items.map(i=>i.status))];
 const chosen=statuses.includes(status)?status:'all';
 const filtered=items.filter(i=>(chosen==='all'||i.status===chosen)&&(i.name+' '+i.detail).toLowerCase().includes(query.trim().toLowerCase()));
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-black/20 p-4">
 <h3 className="font-semibold">Capability evidence explorer</h3>
 <div className="flex flex-wrap gap-3 text-sm"><label>Evidence status<select value={chosen} onChange={e=>setStatus(e.target.value)} className="ml-1 max-w-full rounded bg-slate-800 p-2"><option value="all">All statuses</option>{statuses.map(s=><option key={s}>{s}</option>)}</select></label><label>Search capability<input value={query} onChange={e=>setQuery(e.target.value)} className="ml-1 max-w-full rounded bg-slate-800 p-2"/></label></div>
 <div className="space-y-2">{statuses.map(s=>{const count=items.filter(i=>i.status===s).length;return <button key={s} type="button" aria-pressed={chosen===s} onClick={()=>setStatus(chosen===s?'all':s)} className="block w-full rounded border border-white/10 p-2 text-left"><span className="flex justify-between gap-2 text-xs"><span>{s}</span><strong>{count}</strong></span><span className="mt-1 block h-3 rounded bg-slate-800"><span className="block h-full rounded bg-cyan-500" style={{width:count/items.length*100+'%'}}/></span></button>;})}</div>
 <p className="text-xs text-slate-400">{filtered.length} / {items.length} capabilities. Status counts are not proficiency scores or certification.</p>
 <div className="grid gap-2 sm:grid-cols-2">{filtered.map(i=><button key={i.name} type="button" onClick={()=>onNavigate(i.page)} className="rounded border border-white/10 p-3 text-left hover:border-cyan-400/40"><strong className="block text-sm">{i.name}</strong><span className="text-xs text-slate-400">{i.status}</span></button>)}</div>
 {!filtered.length&&<p className="text-sm text-slate-400">No matching capabilities.</p>}
 </section>;
}
