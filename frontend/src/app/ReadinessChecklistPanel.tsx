'use client';
import {useState} from 'react';
const gates=[
  {area:'Monitoring',items:['External alert delivery','Production alert calibration']},
  {area:'Security',items:['Final production security assessment','Penetration testing']},
  {area:'Reliability',items:['Production inference load test','Full chaos recovery including Redis','Production performance baseline']},
  {area:'Infrastructure',items:['Runtime autoscaling','Runtime rollback','Managed production cluster']},
  {area:'AI quality',items:['Expanded generative RAGAS','Threshold calibration','Production model promotion enforcement']},
  {area:'Documentation',items:['Independent documentation review']},
  {area:'Data protection',items:['Scheduled backups','Encrypted off-site storage','Production restore','Measured RPO / RTO']},
];
export default function ReadinessChecklistPanel(){
  const [filter,setFilter]=useState('all');
  const visible=gates.filter(g=>filter==='all'||g.area===filter);
  const total=gates.reduce((s,g)=>s+g.items.length,0);
  return <section className="space-y-4 rounded-xl border border-amber-400/20 bg-[#11151C] p-4 sm:p-5">
    <h3 className="text-lg font-semibold">Outstanding operational evidence</h3>
    <p className="text-xs text-slate-400">Documented open checks from the 2026-12-20 readiness assessment, not live certification or a completion percentage.</p>
    <div className="rounded-lg bg-white/5 p-3"><span className="text-sm">Open operational checks</span><strong className="block text-2xl text-amber-300">{total}</strong></div>
    <label className="block text-sm">Area<select className="ml-2 rounded bg-slate-800 p-2" value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All areas</option>{gates.map(g=><option key={g.area}>{g.area}</option>)}</select></label>
    {visible.map(g=><details key={g.area} className="rounded-lg bg-white/5 p-3" open={filter!=='all'?true:undefined}><summary className="cursor-pointer text-sm"><span>{g.area} · {g.items.length} open</span><div className="mt-2 h-2 rounded bg-slate-800"><div className="h-full rounded bg-amber-400" style={{width:g.items.length/4*100+'%'}}/></div></summary><ul className="mt-3 space-y-2 text-sm text-slate-300">{g.items.map(item=><li key={item}>○ {item}</li>)}</ul></details>)}
    <p className="text-xs text-slate-400">Bar scale: 0–4 open checks per area. Expand a row to inspect requirements. Release approval is separate and remains outstanding.</p>
  </section>;
}
