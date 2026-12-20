'use client';
import {useState} from 'react';
type Item={id:string;label:string;icon:string};
const groups:Record<string,string[]>={AI:['agents','rag','mlops','quantum','llmops','quality'],Operations:['devops','infra','observability','finops','performance','recovery','readiness','automation'],Governance:['security','agent-control','governance'],Workspace:['overview','data','skills']};
export default function WorkspaceExplorer({items,onNavigate}:{items:readonly Item[];onNavigate:(id:string)=>void}){
 const [query,setQuery]=useState('');
 const [group,setGroup]=useState('All');
 const visible=items.filter(i=>(group==='All'||groups[group]?.includes(i.id))&&(i.label+' '+i.id).toLowerCase().includes(query.trim().toLowerCase()));
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-white/5 p-4"><h3 className="text-lg font-semibold">Workspace explorer</h3><label className="block text-sm">Find a dashboard<input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search modules" className="mt-1 block w-full rounded border border-white/15 bg-slate-900 p-2"/></label><div className="flex flex-wrap gap-2">{['All',...Object.keys(groups)].map(g=><button type="button" key={g} aria-pressed={group===g} onClick={()=>setGroup(g)} className={'rounded-lg border px-3 py-2 text-sm '+(group===g?'border-cyan-400 bg-cyan-400/10':'border-white/15')}>{g} ({g==='All'?items.length:items.filter(i=>groups[g].includes(i.id)).length})</button>)}</div><p className="text-xs text-slate-400">{visible.length} / {items.length} existing dashboards</p><div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{visible.map(i=><button type="button" key={i.id} onClick={()=>onNavigate(i.id)} className="rounded border border-white/10 p-3 text-left hover:border-cyan-400/40"><span className="mr-2" aria-hidden="true">{i.icon}</span>{i.label}</button>)}</div>{!visible.length&&<p className="text-sm text-slate-400">No matching dashboards.</p>}</section>;
}
