'use client';
import {useState} from 'react';
const keys=['faithfulness','answer_relevancy','hallucination'] as const;
type Metric=typeof keys[number];
type Scores=Record<Metric,number>;
type Question={user_input:string;metrics:Scores};
export default function DeepEvalScoreChart({scores,questions,imported}:{scores:Scores;questions?:Question[];imported:boolean}){
 const [metric,setMetric]=useState<Metric>('faithfulness');
 const [page,setPage]=useState(0);
 const rows=questions??[];
 const last=Math.max(0,Math.ceil(rows.length/10)-1);
 const currentPage=Math.min(page,last);
 return <section className="space-y-3 rounded-lg border border-white/10 bg-black/20 p-3">
 <h4 className="font-semibold text-cyan-300">DeepEval score distribution · {imported?'Imported report':'Historical aggregate'}</h4>
 {keys.map(k=><div key={k}><div className="flex justify-between gap-2 text-sm"><span>{k.replaceAll('_',' ')}</span><strong>{(scores[k]*100).toFixed(2)}%</strong></div><div role="img" aria-label={k+': '+scores[k]*100+'%'} className="mt-1 h-3 rounded bg-slate-800"><div className="h-full rounded bg-cyan-500" style={{width:scores[k]*100+'%'}}/></div></div>)}
 <p className="text-xs text-slate-400">Raw reported scores, 0–100%. Hallucination score direction depends on the evaluation implementation; no automatic pass/fail or cross-version comparison.</p>
 {rows.length>0&&<div className="space-y-3 border-t border-white/10 pt-3"><label className="text-sm">Question metric<select value={metric} onChange={e=>{setMetric(e.target.value as Metric);setPage(0);}} className="ml-1 rounded bg-slate-800 p-2">{keys.map(k=><option key={k}>{k}</option>)}</select></label>{rows.slice(currentPage*10,currentPage*10+10).map((q,i)=><div key={currentPage*10+i}><div className="flex justify-between gap-2 text-xs"><span className="min-w-0 break-words">Q{currentPage*10+i+1}: {q.user_input}</span><strong>{(q.metrics[metric]*100).toFixed(1)}%</strong></div><div className="mt-1 h-3 rounded bg-slate-800"><div className="h-full rounded bg-cyan-500" style={{width:q.metrics[metric]*100+'%'}}/></div></div>)}{last>0&&<div className="flex items-center gap-3 text-sm"><button type="button" disabled={currentPage===0} onClick={()=>setPage(currentPage-1)} className="rounded border border-white/20 px-3 py-1 disabled:opacity-40">Previous</button><span>{currentPage+1}/{last+1}</span><button type="button" disabled={currentPage===last} onClick={()=>setPage(currentPage+1)} className="rounded border border-white/20 px-3 py-1 disabled:opacity-40">Next</button></div>}</div>}
 </section>;
}
