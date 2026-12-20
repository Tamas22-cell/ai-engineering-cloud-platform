'use client';
import {useState} from 'react';
import {comparisonPoints,signedBarScale,type ComparisonRun} from './modelComparison.mjs';
export default function ModelComparisonChart({runs}:{runs:readonly ComparisonRun[]}){
 const [metric,setMetric]=useState('mae');
 const [limit,setLimit]=useState(10);
 const points=comparisonPoints(runs,metric);
 const chart=signedBarScale(points);
 const visible=chart.bars.slice(0,limit);
 return <section className="space-y-3 rounded-xl border border-cyan-400/20 bg-black/20 p-3">
 <h4 className="font-semibold text-cyan-300">Experiment metric comparison</h4>
 <div className="flex flex-wrap gap-3 text-sm"><label>Metric<select value={metric} onChange={e=>setMetric(e.target.value)} className="ml-1 rounded bg-slate-800 p-2"><option value="mae">MAE</option><option value="rmse">RMSE</option><option value="r2">R²</option></select></label><label>Top rows<select value={limit} onChange={e=>setLimit(Number(e.target.value))} className="ml-1 rounded bg-slate-800 p-2">{[10,20,50].map(n=><option key={n}>{n}</option>)}</select></label></div>
 <p className="text-xs text-slate-400">{metric==='r2'?'Higher R²':'Lower error'} first · {points.filter(p=>p.value!==null).length} available of {runs.length} loaded runs</p>
 {visible.map(p=><div key={p.id}><div className="flex justify-between gap-2 text-xs"><span className="font-mono">{p.id.slice(0,12)}</span><strong>{p.value===null?'Unavailable':p.value.toFixed(4)}</strong></div><div role="img" aria-label={p.id+' '+metric+': '+(p.value??'unavailable')} className="relative mt-1 h-4 rounded bg-slate-800"><div className="absolute inset-y-0 w-px bg-slate-300" style={{left:chart.zero+'%'}}/>{p.value!==null&&<div className={'absolute inset-y-0 rounded '+(p.value<0?'bg-amber-400':'bg-cyan-500')} style={{left:p.left+'%',width:p.width+'%'}}/>}</div></div>)}
 {!visible.length&&<p className="text-sm text-slate-400">No comparable dataset results.</p>}
 <p className="text-xs text-slate-400">Same dataset version required by the existing comparison. A shared version does not prove identical evaluation splits or protocols. Missing metrics are not zero. The chart does not change the existing MAE-based staging selection.</p>
 </section>;
}
