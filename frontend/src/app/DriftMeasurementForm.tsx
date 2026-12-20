'use client';
import {useEffect,useState,useRef,type RefObject} from 'react';
import {driftFields,parseDriftMetrics,type DriftField} from './driftInput.mjs';
export type PerformanceSeed = {baseline:{latency_ms:number;throughput:number};current:{latency_ms:number;throughput:number}};
type Props={model:string;request:(path:string,options?:RequestInit)=>Promise<Response>;onSaved:()=>void;disabled:boolean;detailsRef:RefObject<HTMLDetailsElement|null>;performanceSeed?:PerformanceSeed};
const labels:Record<DriftField,string>={faithfulness:'Faithfulness (0–1)',answer_relevancy:'Answer relevancy (0–1)',hallucination_rate:'Hallucination rate (0–1; lower is better)',latency_ms:'Latency (ms)',throughput:'Throughput (same unit in both runs)'};
export default function DriftMeasurementForm({model,request,onSaved,disabled,detailsRef,performanceSeed}:Props){
 const [baseline,setBaseline]=useState<Partial<Record<DriftField,string>>>({});
 const [current,setCurrent]=useState<Partial<Record<DriftField,string>>>({});
 const [busy,setBusy]=useState(false);
 const [message,setMessage]=useState('');
 const pending=useRef(false);
 useEffect(()=>{
  if(!performanceSeed)return;
  setBaseline(old=>({...old,latency_ms:String(performanceSeed.baseline.latency_ms),throughput:String(performanceSeed.baseline.throughput)}));
  setCurrent(old=>({...old,latency_ms:String(performanceSeed.current.latency_ms),throughput:String(performanceSeed.current.throughput)}));
  setMessage('Copied measured P95 latency (ms) and throughput (tokens/s). Enter the three quality metrics from matching evaluations before saving.');
 },[performanceSeed]);
 async function submit(e:React.FormEvent){
  e.preventDefault();if(pending.current||disabled)return;
  setMessage('');
  try{
   const name=model.trim();if(!name||name.length>200)throw Error('Model name must be 1–200 characters.');
   const payload={model_name:name,baseline:parseDriftMetrics(baseline),current:parseDriftMetrics(current)};
   pending.current=true;setBusy(true);
   const res=await request('/model-drift/detect',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
   if(!res.ok)throw Error('Drift API HTTP '+res.status);
   setMessage('Measurement report saved.');onSaved();
  }catch(e){setMessage(e instanceof Error?e.message:'Save failed');}
  finally{pending.current=false;setBusy(false);}
 }
 return <details ref={detailsRef} className="rounded-lg border border-cyan-400/20 p-3"><summary className="cursor-pointer font-semibold text-cyan-300">Record baseline and current measurements</summary><form onSubmit={submit} className="mt-3 space-y-3">
 <p className="text-xs text-slate-400">Enter measured values only. Use matching dataset, evaluation method, hardware and workload. No GPU or evaluation run is started here. Hallucination rate must be a true error rate, not a compliance score.</p>
 {driftFields.map(key=><fieldset key={key} className="grid gap-2 sm:grid-cols-2"><legend className="text-sm">{labels[key]}</legend>{(['baseline','current'] as const).map(side=><label key={side} className="text-xs">{side}<input required type="number" step="any" min={0} max={key==='latency_ms'||key==='throughput'?undefined:1} value={(side==='baseline'?baseline:current)[key]??''} onChange={e=>(side==='baseline'?setBaseline:setCurrent)(old=>({...old,[key]:e.target.value}))} disabled={busy||disabled} className="mt-1 block w-full rounded border border-white/15 bg-slate-900 p-2"/></label>)}</fieldset>)}
 <button type="submit" disabled={busy||disabled||!model.trim()} className="rounded bg-cyan-700 px-4 py-2 text-sm disabled:opacity-40">{busy?'Saving…':'Detect drift and save report'}</button>{message&&<p role="status" className="text-sm">{message}</p>}
 </form></details>;
}
