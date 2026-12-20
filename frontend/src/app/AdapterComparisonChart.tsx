'use client';
import {useState} from 'react';
import {adapterGroups,adapterPoints,type AdapterChartReport} from './adapterChart.mjs';
import {signedBarScale} from './modelComparison.mjs';
export default function AdapterComparisonChart({reports}:{reports:readonly AdapterChartReport[]}){
 const [group,setGroup]=useState('');
 const [metric,setMetric]=useState('');
 const groups=adapterGroups(reports);
 const selected=groups.find(g=>g.key===group)??groups[0];
 const metrics=[...new Set((selected?.reports??[]).flatMap(r=>Object.keys(r.metrics)))].sort();
 const chosen=metrics.includes(metric)?metric:metrics[0];
 const points=chosen?adapterPoints(selected?.reports??[],chosen):[];
 const chart=signedBarScale(points);
 const methods=new Map(points.map(p=>[p.id,p.method]));
 return <section className="space-y-3 rounded-lg border border-cyan-400/20 bg-black/20 p-3">
 <h5 className="font-semibold text-sm text-cyan-300">Adapter evaluation comparison</h5>
 {selected&&<label className="block text-xs">Matching evaluation context<select className="mt-1 block w-full rounded bg-slate-800 p-2" value={selected.key} onChange={e=>{setGroup(e.target.value);setMetric('');}}>{groups.map(g=><option key={g.key} value={g.key}>{g.label}</option>)}</select></label>}
 {chosen&&<label className="block text-xs">Metric<select className="mt-1 block w-full rounded bg-slate-800 p-2" value={chosen} onChange={e=>setMetric(e.target.value)}>{metrics.map(m=><option key={m}>{m}</option>)}</select></label>}
 {chart.bars.map(b=><div key={b.id}><div className="flex justify-between gap-2 text-xs"><span>{methods.get(b.id)} · {b.id.slice(0,8)}</span><strong>{b.value===null?'Unavailable':b.value.toFixed(4)}</strong></div><div role="img" aria-label={(methods.get(b.id)??'Adapter')+' '+(b.value??'unavailable')} className="relative mt-1 h-3 rounded bg-slate-800"><div className="absolute inset-y-0 w-px bg-slate-400" style={{left:chart.zero+'%'}}/>{b.value!==null&&<div className="absolute inset-y-0 rounded bg-cyan-500" style={{left:b.left+'%',width:b.width+'%'}}/>}</div></div>)}
 <p className="text-xs text-slate-400">Matching base model, evaluation dataset, evaluator and evaluation provenance only. Metric definitions and split integrity still require review. No automatic winner or missing-value imputation. Imported reports are unverified.</p>
 </section>;
}
