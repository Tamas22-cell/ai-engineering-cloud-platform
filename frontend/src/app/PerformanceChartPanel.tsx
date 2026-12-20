'use client';
import {useState} from 'react';
import {loadRuns,loadComparison,thresholdChecks,type LoadMetric} from './performanceChart.mjs';
const labels:Record<LoadMetric,string>={requests:'Total requests',throughput:'Requests per second',p95:'P95 latency (ms)',p99:'P99 latency (ms)',vus:'Peak virtual users'};
export default function PerformanceChartPanel(){
  const [metric,setMetric]=useState<LoadMetric>('throughput');
  const rows=loadComparison(loadRuns,metric);
  const checks=thresholdChecks(loadRuns);
  const ratio=loadRuns[1].throughput/loadRuns[0].throughput;
  return <section className="space-y-4 rounded-xl border border-cyan-400/20 bg-[#11151C] p-4 sm:p-5">
    <h3 className="text-lg font-semibold">Load benchmark comparison</h3>
    <p className="text-xs text-slate-400">Historical local k6 health-endpoint data · 2026-12-20. Different load and duration; not an inference benchmark.</p>
    <div className="grid gap-2 sm:grid-cols-3 text-sm">
      <div className="rounded-lg bg-white/5 p-3">Throughput ratio<strong className="block text-xl text-cyan-300">{ratio.toFixed(2)}×</strong></div>
      <div className="rounded-lg bg-white/5 p-3">Latency thresholds<strong className="block text-xl text-emerald-300">{checks.filter(c=>c.passed).length}/{checks.length}</strong></div>
      <div className="rounded-lg bg-white/5 p-3">HTTP failures<strong className="block text-xl text-emerald-300">{loadRuns.reduce((s,r)=>s+r.failures,0)}</strong></div>
    </div>
    <label className="block text-sm">Compare metric<select value={metric} onChange={e=>setMetric(e.target.value as LoadMetric)} className="ml-2 max-w-full rounded bg-slate-800 p-2">{Object.entries(labels).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
    {rows.map((row,i)=><div key={row.name} className="space-y-2">
      <div className="flex flex-wrap justify-between gap-2 text-sm"><span>{row.name}</span><span>{row.value.toLocaleString('en-US')} {metric==='p95'||metric==='p99'?'ms':metric==='throughput'?'req/s':''}{row.target!==null?' · limit '+row.target+' ms':''}</span></div>
      <div role="img" aria-label={row.name+' '+labels[metric]+': '+row.value+(row.target!==null?', limit '+row.target:'')} className="relative h-6 rounded bg-slate-800"><div className={'h-full rounded '+(i===0?'bg-cyan-500':'bg-indigo-400')} style={{width:row.percent+'%'}}/>{row.targetPercent!==null&&<div className="absolute inset-y-0 w-0.5 bg-amber-300" style={{left:'min(calc(100% - 2px), '+row.targetPercent+'%)'}}/>}</div>
    </div>)}
    <p className="text-xs text-slate-400">Bars share the same scale for the selected metric. Amber markers show each test's own latency threshold. Throughput ratio compares two historical workloads, not a measured optimization gain.</p>
  </section>;
}
