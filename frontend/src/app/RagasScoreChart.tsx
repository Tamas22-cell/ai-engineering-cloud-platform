'use client';
import {useState} from 'react';
const keys=['faithfulness','context_precision','context_recall'] as const;
type Metric=typeof keys[number];
type Scores=Record<Metric,number>;
type Question={user_input:string;metrics:Scores};
const label=(key:Metric)=>key.replaceAll('_',' ');
export default function RagasScoreChart({baseline,current,questions}:{baseline:Scores;current?:Scores;questions?:Question[]}){
 const [metric,setMetric]=useState<Metric>('faithfulness');
 const [page,setPage]=useState(0);
 const [order,setOrder]=useState('source');
 const rows=(questions??[]).map((q,i)=>({...q,index:i+1}));
 if(order==='lowest')rows.sort((a,b)=>a.metrics[metric]-b.metrics[metric]);
 const last=Math.max(0,Math.ceil(rows.length/10)-1);
 const currentPage=Math.min(page,last);
 return <section className="space-y-4 rounded-lg border border-white/10 bg-black/20 p-4">
  <h4 className="font-semibold text-cyan-300">RAGAS quality comparison</h4>
  {keys.map(key=><div key={key} className="space-y-2"><p className="text-sm capitalize">{label(key)}</p>
   <div className="flex items-center gap-2 text-xs"><span className="w-20">Historical</span><div className="h-3 flex-1 rounded bg-slate-800"><div className="h-full rounded bg-slate-400" style={{width:baseline[key]*100+'%'}}/></div><span className="w-16 text-right">{(baseline[key]*100).toFixed(1)}%</span></div>
   {current&&<div className="flex items-center gap-2 text-xs"><span className="w-20">Imported</span><div className="h-3 flex-1 rounded bg-slate-800"><div className="h-full rounded bg-cyan-400" style={{width:current[key]*100+'%'}}/></div><span className="w-16 text-right">{(current[key]*100).toFixed(1)}%</span></div>}
  </div>)}
  <p className="text-xs text-slate-400">Scale 0–100%. Historical aggregate versus imported aggregate; datasets and judges may differ, so this is not a controlled regression comparison.</p>
  {questions&&questions.length>0&&<div className="space-y-3 border-t border-white/10 pt-3">
   <h5 className="font-medium">Imported question scores</h5>
   <div className="flex flex-wrap gap-2 text-sm"><label>Metric<select className="ml-1 rounded bg-slate-800 p-2" value={metric} onChange={e=>{setMetric(e.target.value as Metric);setPage(0);}}>{keys.map(k=><option key={k} value={k}>{label(k)}</option>)}</select></label><label>Order<select className="ml-1 rounded bg-slate-800 p-2" value={order} onChange={e=>{setOrder(e.target.value);setPage(0);}}><option value="source">Report order</option><option value="lowest">Lowest score first</option></select></label></div>
   {rows.slice(currentPage*10,currentPage*10+10).map(q=><div key={q.index}><div className="flex justify-between gap-2 text-xs"><span className="min-w-0 break-words">Q{q.index}: {q.user_input}</span><strong>{(q.metrics[metric]*100).toFixed(1)}%</strong></div><div role="img" aria-label={'Question '+q.index+' '+metric+': '+q.metrics[metric]*100+'%'} className="mt-1 h-3 rounded bg-slate-800"><div className="h-full rounded bg-cyan-500" style={{width:q.metrics[metric]*100+'%'}}/></div></div>)}
   {last>0&&<div className="flex items-center gap-3 text-sm"><button type="button" disabled={currentPage===0} onClick={()=>setPage(currentPage-1)} className="rounded border border-white/20 px-3 py-1 disabled:opacity-40">Previous</button><span>{currentPage+1}/{last+1}</span><button type="button" disabled={currentPage===last} onClick={()=>setPage(currentPage+1)} className="rounded border border-white/20 px-3 py-1 disabled:opacity-40">Next</button></div>}
  </div>}
 </section>;
}
