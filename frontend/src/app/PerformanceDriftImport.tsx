'use client';
import {useState,useRef,type RefObject} from 'react';
import type {PerformanceSeed} from './DriftMeasurementForm';
import historical from './llm_benchmark_report.json';
import {parsePerformanceReport,comparePerformanceReports,type PerformanceReport} from './performanceDrift.mjs';
const recorded=parsePerformanceReport(historical);
export default function PerformanceDriftImport({model,currentInputRef,onUsePerformance}:{model:string;currentInputRef:RefObject<HTMLInputElement|null>;onUsePerformance:(values:PerformanceSeed)=>void}){
 const [baseline,setBaseline]=useState<PerformanceReport|null>(recorded);
 const [current,setCurrent]=useState<PerformanceReport|null>(null);
 const [concurrency,setConcurrency]=useState(1);
 const [confirmed,setConfirmed]=useState(false);
 const [errors,setErrors]=useState({baseline:'',current:''});
 const ids=useRef({baseline:0,current:0});
 const baselineInput=useRef<HTMLInputElement>(null);
 async function load(file:File|undefined,side:'baseline'|'current'){
  const id=++ids.current[side];setErrors(old=>({...old,[side]:''}));setConfirmed(false);
  if(side==='current')setCurrent(null);else setBaseline(file?null:recorded);
  if(!file)return;
  try{
   if(file.size>2*1024*1024)throw Error('Maximum report size is 2 MB');
   const result=parsePerformanceReport(JSON.parse((await file.text()).replace(/^\uFEFF/,'')));
   if(ids.current[side]!==id)return;
   if(result.model!==model.trim())throw Error('Report model differs from selected model');
   if(side==='current')setCurrent(result);else setBaseline(result);
  }catch(e){if(ids.current[side]===id)setErrors(old=>({...old,[side]:e instanceof Error?e.message:'Import failed'}));}
 }
 const options=(baseline?.results??[]).filter(r=>!current||current.results.some(c=>c.concurrency===r.concurrency)).map(r=>r.concurrency);
 const selected=options.includes(concurrency)?concurrency:options[0];
 const reference=baseline?.model===model.trim()?baseline.results.find(r=>r.concurrency===selected):undefined;
 let result:ReturnType<typeof comparePerformanceReports>|null=null;let comparisonError='';
 if(current&&confirmed&&reference&&baseline){try{result=comparePerformanceReports(baseline,current,selected);}catch(e){comparisonError=e instanceof Error?e.message:'Comparison unavailable';}}
 return <section className="space-y-3 rounded-xl border border-cyan-400/30 bg-black/20 p-4">
 <h3 className="font-semibold text-cyan-300">Benchmark-driven performance drift</h3>
 <p className="text-xs text-slate-400">Recorded benchmark is preloaded. Import a newer report from the same benchmark script to calculate performance drift automatically. No manual metric entry.</p>
 <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm">Baseline report (optional replacement)<input ref={baselineInput} type="file" accept=".json,application/json" onChange={e=>void load(e.target.files?.[0],'baseline')} className="mt-1 block w-full text-xs"/></label><label className="text-sm">Current benchmark report<input ref={currentInputRef} type="file" accept=".json,application/json" onChange={e=>void load(e.target.files?.[0],'current')} className="mt-1 block w-full text-xs"/></label></div>
 <p className="text-xs break-words">{baseline?<>Baseline: {baseline.model} · {baseline.engine} · {new Date(baseline.timestamp).toLocaleString()}</>: 'Baseline unavailable — select a valid report or restore the recorded baseline.'}</p>
 {!baseline&&<button type="button" className="rounded border border-white/20 px-3 py-2 text-sm" onClick={()=>{++ids.current.baseline;if(baselineInput.current)baselineInput.current.value='';setBaseline(recorded);setErrors(old=>({...old,baseline:''}));setConfirmed(false);}}>Restore recorded baseline</button>}
 {current&&<p className="text-xs">Current: {new Date(current.timestamp).toLocaleString()}</p>}
 <label className="text-sm">Concurrency<select className="ml-1 rounded bg-slate-800 p-2" value={selected??''} onChange={e=>setConcurrency(Number(e.target.value))}>{options.map(n=><option key={n}>{n}</option>)}</select></label>
 {reference?<div className="grid grid-cols-2 gap-2 text-sm"><div className="rounded bg-white/5 p-3">Baseline P95<br/><strong>{reference.latency_ms?.toFixed(1)??'Unavailable'} ms</strong></div><div className="rounded bg-white/5 p-3">Baseline throughput<br/><strong>{reference.throughput?.toFixed(2)??'Unavailable'} tok/s</strong></div></div>:<p className="text-xs text-amber-300">No matching baseline for selected model and concurrency.</p>}
 {current&&reference&&<label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>I confirm matching hardware, software settings, prompt and token limits.</label>}
 {errors.baseline&&<p role="alert" className="text-sm text-amber-300">Baseline import: {errors.baseline}</p>}
 {errors.current&&<p role="alert" className="text-sm text-amber-300">Current import: {errors.current}</p>}
 {comparisonError&&<p role="alert" className="text-sm text-amber-300">{comparisonError}</p>}
 {result?<div className="space-y-3"><p className="font-semibold">Performance-only score: {result.score.toFixed(2)} / 100 · {result.status}</p>{result.metrics.map(m=><div key={m.label} className="space-y-1"><p className="text-sm">{m.label} · {m.status}</p>{[['Baseline',m.baseline],['Current',m.current]].map(([label,v])=><div key={label} className="flex items-center gap-2 text-xs"><span className="w-16">{label}</span><div className="h-3 flex-1 rounded bg-slate-800"><div className={'h-full rounded '+(label==='Baseline'?'bg-slate-400':'bg-cyan-400')} style={{width:Number(v)/Math.max(m.baseline,m.current)*100+'%'}}/></div><span>{Number(v).toFixed(2)}</span></div>)}<p className="text-xs">Degradation {(m.degradation*100).toFixed(2)}% · warning threshold {m.threshold*100}%</p></div>)}</div>:<p className="text-sm text-slate-400">Awaiting comparable current measurements.</p>}
  {result && <button type="button" className="rounded border border-cyan-500/40 px-3 py-2 text-sm text-cyan-200" onClick={()=>{
  const [latency,throughput]=result.metrics;
  onUsePerformance({baseline:{latency_ms:latency.baseline,throughput:throughput.baseline},current:{latency_ms:latency.current,throughput:throughput.current}});
 }}>Use measured performance in full report</button>}
<p className="text-xs text-slate-400">Local comparison only, not saved to PostgreSQL. Quality drift is not inferred from performance and requires separate matching evaluation data. Imported reports are not independently verified.</p>
 </section>;
}
