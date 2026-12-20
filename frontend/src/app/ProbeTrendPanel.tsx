'use client';
import {useState} from 'react';
import {summarizeSamples} from './operationalMetrics.mjs';
type Sample={endpoint:string;ms:number;ok:boolean;status:number|null;at:string};
export default function ProbeTrendPanel({samples}:{samples:Sample[]}){
  const [windowSize,setWindowSize]=useState(30);
  const [endpoint,setEndpoint]=useState('/backend/health/live');
  const [mode,setMode]=useState('latency');
  const [selectedAt,setSelectedAt]=useState('');
  const rows=samples.filter(s=>s.endpoint===endpoint).slice(-windowSize);
  const stats=summarizeSamples(rows);
  const max=Math.max(1,...rows.map(s=>s.ms));
  const healthy=rows.length-stats.failures;
  const selected=rows.find(r=>r.at===selectedAt)??rows[rows.length-1];
  return <section className="space-y-3 rounded-xl border border-white/10 bg-black/20 p-4">
    <h3 className="font-semibold">Probe history</h3>
    <div className="flex flex-wrap gap-3 text-sm">
      <label>Endpoint<select value={endpoint} onChange={e=>setEndpoint(e.target.value)} className="ml-1 rounded bg-slate-800 p-2"><option value="/backend/health/live">FastAPI</option><option value="/backend/health/ready">Database readiness</option></select></label>
      <label>Samples<select value={windowSize} onChange={e=>setWindowSize(Number(e.target.value))} className="ml-1 rounded bg-slate-800 p-2">{[10,30,60].map(n=><option key={n}>{n}</option>)}</select></label>
      <label>View<select value={mode} onChange={e=>setMode(e.target.value)} className="ml-1 rounded bg-slate-800 p-2"><option value="latency">Latency</option><option value="health">Probe outcomes</option></select></label>
    </div>
    {rows.length===0?<p className="text-sm text-slate-400">Waiting for samples.</p>:<>
      <div className="grid gap-2 sm:grid-cols-3 text-sm"><div>Healthy: <strong>{healthy}/{rows.length}</strong></div><div>P95: <strong>{stats.p95} ms</strong></div><div>Failure rate: <strong>{stats.errorRate?.toFixed(1)}%</strong></div></div>
      {selected&&<p role="status" className="text-xs text-cyan-200">Selected: {new Date(selected.at).toLocaleTimeString()} · {selected.ms} ms · {selected.status===null?'No HTTP response':'HTTP '+selected.status} · {selected.ok?'Healthy':'Failed'}</p>}
      {mode==='latency'?<div className="overflow-x-auto"><div className="relative flex h-36 items-end gap-1 border-b border-white/20" style={{minWidth:Math.max(240,rows.length*12)}}>
        {rows.map((r,i)=><button type="button" aria-pressed={selected?.at===r.at} aria-label={'Probe '+(i+1)+' '+r.ms+' ms'} onClick={()=>setSelectedAt(r.at)} key={i} title={new Date(r.at).toLocaleTimeString()+' · '+r.ms+' ms · '+(r.ok?'healthy':'failed')} className={'flex-1 rounded-t '+(selected?.at===r.at?'ring-2 ring-white ':'')+(r.ok?'bg-cyan-500':'bg-red-400')} style={{height:Math.max(1,r.ms/max*100)+'%'}}/>)}
        {stats.p95!==null&&<div aria-hidden="true" className="pointer-events-none absolute inset-x-0 border-t border-dashed border-amber-300" style={{bottom:Math.min(99,stats.p95/max*100)+'%'}}/>}
      </div></div>:<div role="img" aria-label={healthy+' healthy and '+stats.failures+' failed probes'} className="flex h-6 overflow-hidden rounded bg-slate-800"><div className="bg-emerald-500" style={{width:healthy/rows.length*100+'%'}}/><div className="bg-red-400" style={{width:stats.failures/rows.length*100+'%'}}/></div>}
      <p className="text-xs text-slate-400">{mode==='latency'?'Amber line: P95 of selected samples. Maximum '+max+' ms.':'Green: healthy probes. Red: failed probes.'} Browser session only; not production uptime.</p>
    </>}
  </section>;
}
