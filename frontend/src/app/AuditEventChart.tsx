'use client';
import {useState} from 'react';
import {auditCounts,auditFilter} from './auditChart.mjs';
type Event={id:string;event_type:string;created_at:string;user_id:string|null};
export default function AuditEventChart({events}:{events:readonly Event[]}){
 const [category,setCategory]=useState('all');
 const [query,setQuery]=useState('');
 const categories=auditCounts(events);
 const selected=categories.some(c=>c.label===category)?category:'all';
 const filtered=auditFilter(events,selected,query);
 const counts=auditCounts(filtered);
 return <section className="space-y-3 rounded-lg border border-white/10 bg-black/20 p-3">
 <h4 className="font-semibold text-cyan-300">Audit event distribution</h4>
 <div className="flex flex-wrap gap-3 text-sm"><label>Event type<select className="ml-1 max-w-full rounded bg-slate-800 p-2" value={selected} onChange={e=>setCategory(e.target.value)}><option value="all">All events</option>{categories.filter(c=>c.label!=='Unknown').map(c=><option key={c.label}>{c.label}</option>)}</select></label><label>Search event<input className="ml-1 max-w-full rounded bg-slate-800 p-2" value={query} onChange={e=>setQuery(e.target.value)}/></label></div>
 <p className="text-sm">{filtered.length} / {events.length} loaded events</p>
 {counts.map(c=><div key={c.label}><div className="flex justify-between gap-2 text-sm"><span className="break-all">{c.label}</span><strong>{c.count}</strong></div><div role="img" aria-label={c.label+': '+c.count+' events'} className="mt-1 h-3 rounded bg-slate-800"><div className="h-full rounded bg-cyan-500" style={{width:c.count/filtered.length*100+'%'}}/></div></div>)}
 {!filtered.length&&<p className="text-xs text-slate-400">No matching events.</p>}
 <details><summary className="cursor-pointer text-sm">Selected event timestamps</summary><div className="mt-2 max-h-60 overflow-auto">{filtered.map(e=><div key={e.id} className="flex flex-wrap justify-between gap-2 border-t border-white/10 py-2 text-xs"><span>{e.event_type}</span><span>{new Date(e.created_at).toLocaleString()}</span></div>)}</div></details>
 <p className="text-xs text-slate-400">Admin-only loaded audit records, not all historical events or a threat detection rate. No account IDs or IP addresses are included in this visualization.</p>
 </section>;
}
