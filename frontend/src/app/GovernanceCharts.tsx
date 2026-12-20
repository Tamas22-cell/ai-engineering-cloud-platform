'use client';
import {useState} from 'react';
import {approvalBreakdown,fixtureBreakdown,promptVersionPoints} from './governanceChart.mjs';
function CountBars({rows}:{rows:{label:string;count:number}[]}){
 const total=rows.reduce((s,r)=>s+r.count,0);
 return <div className="space-y-2">{rows.map(r=><div key={r.label}><div className="flex justify-between gap-2 text-sm"><span>{r.label}</span><strong>{r.count}</strong></div><div role="img" aria-label={r.label+': '+r.count+' of '+total} className="mt-1 h-3 rounded bg-slate-800"><div className="h-full rounded bg-cyan-500" style={{width:(total?r.count/total*100:0)+'%'}}/></div></div>)}</div>;
}
export function ApprovalChart({records,loaded,checkedAt}:{records:readonly {status:string;expires_at:string;consumed_at?:string|null}[];loaded:boolean;checkedAt:number}){
 return <section className="space-y-3 rounded-lg border border-white/10 bg-black/20 p-3"><h4 className="font-semibold">Approval lifecycle distribution</h4>{loaded?<CountBars rows={approvalBreakdown(records,checkedAt)}/>:<p className="text-sm text-slate-400">Refresh to load approval records.</p>}<p className="text-xs text-slate-400">Last loaded records only. Expiration evaluated at refresh time; consumed records have precedence. Not a live queue or execution authorization.</p></section>;
}
export function FixtureChart({results}:{results:readonly {passed:boolean}[]}){
 return <section className="space-y-2 rounded-lg bg-black/20 p-3"><h4 className="font-semibold">Synthetic fixture outcomes</h4><CountBars rows={fixtureBreakdown(results)}/><p className="text-xs text-slate-400">Matched expected labels, not real-world detection accuracy.</p></section>;
}
export function PromptVersionChart({versions}:{versions:readonly {version:number;template:string;is_active:boolean}[]}){
 const [activeOnly,setActiveOnly]=useState(false);
 const points=promptVersionPoints(versions);
 const max=Math.max(1,...points.map(p=>p.characters));
 const visible=points.filter(p=>!activeOnly||p.active);
 return <section className="space-y-3 rounded-lg border border-white/10 bg-black/20 p-3"><h4 className="font-semibold">Prompt version inventory</h4><p className="text-sm">Loaded: {points.length} · Active: {points.filter(p=>p.active).length}</p><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={activeOnly} onChange={e=>setActiveOnly(e.target.checked)}/>Active only</label>{visible.map(p=><div key={p.version}><div className="flex justify-between gap-2 text-sm"><span>v{p.version} · {p.active?'ACTIVE':'INACTIVE'}</span><strong>{p.characters} chars</strong></div><div role="img" aria-label={'Version '+p.version+', '+p.characters+' characters'} className="mt-1 h-3 rounded bg-slate-800"><div className={'h-full rounded '+(p.active?'bg-emerald-500':'bg-slate-500')} style={{width:p.characters/max*100+'%'}}/></div></div>)}{!visible.length&&<p className="text-xs text-slate-400">No matching loaded versions.</p>}<p className="text-xs text-slate-400">Template character count, not token cost, quality or A/B evaluation. No activation is performed by this chart.</p></section>;
}
