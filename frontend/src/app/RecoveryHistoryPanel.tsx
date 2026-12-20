'use client';
import {useState} from 'react';
const drills=[{date:'2026-11-25',tables:14},{date:'2026-12-20',tables:18}];
export default function RecoveryHistoryPanel(){
  const [selected,setSelected]=useState(drills[1].date);
  const current=drills.find(d=>d.date===selected)??drills[1];
  return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-[#11151C] p-4">
    <h3 className="text-lg font-semibold">Recorded local restore history</h3>
    <p className="text-xs text-slate-400">Historical public table counts, not data recovery percentages or measured recovery time.</p>
    {drills.map(d=><button type="button" key={d.date} aria-pressed={selected===d.date} onClick={()=>setSelected(d.date)} className="block w-full rounded-lg bg-white/5 p-3 text-left">
      <span className="flex justify-between gap-2 text-sm"><span>{d.date}</span><strong>{d.tables} tables</strong></span>
      <span className="mt-2 block h-4 rounded bg-slate-800"><span className={'block h-full rounded '+(selected===d.date?'bg-cyan-300':'bg-cyan-600')} style={{width:d.tables/18*100+'%'}}/></span>
    </button>)}
    <p role="status" className="text-sm">Selected drill: {current.date} · {current.tables} restored public tables. Duration and row-level reconciliation not recorded.</p>
    <p className="text-xs text-slate-400">Scale: 0–18 tables (largest recorded count). Different schema versions may contain different numbers of tables.</p>
  </section>;
}
