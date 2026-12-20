'use client';
import {useState} from 'react';
import {metrics,benchmarkPoints,type LlmMetric,type LlmResult} from './llmChart.mjs';
export default function LlmMetricChart({results}:{results:readonly LlmResult[]}){
  const [metric,setMetric]=useState<LlmMetric>('ttft');
  const [selected,setSelected]=useState<number|null>(null);
  const points=benchmarkPoints(results,metric);
  const values=points.flatMap(p=>p.value===null?[]:[p.value]);
  const max=Math.max(1,...values,...(metric==='efficiency'||metric==='errors'?[100]:[]));
  const active=points.find(p=>p.concurrency===selected)??points[0];
  const format=(value:number|null)=>value===null?'Unavailable':value.toLocaleString('en-US',{maximumFractionDigits:2});
  const reference=metric==='efficiency'?100:metric==='speedup'?1:null;
  return <section className="space-y-4 rounded-xl border border-white/10 bg-black/20 p-4">
    <h4 className="font-semibold text-cyan-300">Interactive inference benchmark</h4>
    <label className="block text-sm">Metric<select value={metric} onChange={e=>setMetric(e.target.value as LlmMetric)} className="ml-2 max-w-full rounded bg-slate-800 p-2">{Object.entries(metrics).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
    {points.length===0?<p className="text-sm text-slate-400">No benchmark runs recorded.</p>:<>
      <div className="grid gap-2 sm:grid-cols-3 text-sm">
        <div className="rounded bg-white/5 p-3">Minimum<strong className="block text-xl">{values.length?format(Math.min(...values)):'—'}</strong></div>
        <div className="rounded bg-white/5 p-3">Maximum<strong className="block text-xl">{values.length?format(Math.max(...values)):'—'}</strong></div>
        <div className="rounded bg-white/5 p-3">Selected · concurrency {active.concurrency}<strong className="block text-xl text-cyan-300">{format(active.value)}</strong></div>
      </div>
      {points.map(point=><button type="button" key={point.concurrency} aria-pressed={active.concurrency===point.concurrency} onClick={()=>setSelected(point.concurrency)} className="block w-full rounded-lg bg-white/5 p-3 text-left">
        <span className="flex justify-between gap-2 text-sm"><span>{point.concurrency} concurrent requests</span><strong>{format(point.value)}</strong></span>
        <span className="relative mt-2 block h-4 rounded bg-slate-800">{point.value!==null&&<span className={'block h-full rounded '+(active.concurrency===point.concurrency?'bg-cyan-300':'bg-cyan-600')} style={{width:point.value/max*100+'%'}}/>}{reference!==null&&<span aria-hidden="true" className="absolute inset-y-0 w-0.5 bg-amber-300" style={{left:'min(calc(100% - 2px), '+reference/max*100+'%)'}}/>}</span>
      </button>)}
      <p className="text-xs text-slate-400">Common scale: 0–{format(max)}. {metric==='efficiency'?'100% reference is ideal linear throughput scaling, not GPU utilization.':metric==='speedup'?'1× reference is concurrency-one throughput.':'Recorded values only; not live inference telemetry.'} Missing values are not zero.</p>
    </>}
  </section>;
}
