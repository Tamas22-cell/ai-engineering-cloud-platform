'use client';
import {useState} from 'react';
type Row={id:number;created_at:string;report:{drift_score:number;status:string;alert_count:number}};
export default function DriftHistoryChart({history}:{history:Row[]}){
 const [metric,setMetric]=useState<'score'|'alerts'>('score');
 const [limit,setLimit]=useState(20);
 const rows=[...history].filter(r=>Number.isFinite(Date.parse(r.created_at))).sort((a,b)=>Date.parse(a.created_at)-Date.parse(b.created_at)).slice(-limit);
 const value=(r:Row)=>metric==='score'?r.report.drift_score:r.report.alert_count;
 const valid=(r:Row)=>Number.isFinite(value(r))&&value(r)>=0&&(metric!=='score'||value(r)<=100);
 const max=Math.max(metric==='score'?100:1,...rows.filter(valid).map(value));
 return <section className="space-y-3 rounded-lg border border-white/10 bg-black/20 p-3">
  <h4 className="font-semibold text-cyan-300">Stored drift trend</h4>
  <div className="flex flex-wrap gap-3 text-sm"><label>Metric<select value={metric} onChange={e=>setMetric(e.target.value as 'score'|'alerts')} className="ml-2 rounded bg-slate-800 p-2"><option value="score">Drift score</option><option value="alerts">Alert count</option></select></label><label>Records<select value={limit} onChange={e=>setLimit(Number(e.target.value))} className="ml-2 rounded bg-slate-800 p-2">{[10,20,50].map(n=><option key={n}>{n}</option>)}</select></label></div>
  {rows.length===0?<p className="text-sm text-slate-400">No stored reports.</p>:<div className="overflow-x-auto"><div className="flex h-36 items-end gap-1 border-b border-white/20" style={{minWidth:Math.max(240,rows.length*18)}}>
   {rows.map(r=><div key={r.id} title={new Date(r.created_at).toLocaleString()+' · '+(valid(r)?value(r):'Unavailable')+' · '+r.report.status} className={'flex-1 rounded-t '+(!valid(r)?'bg-slate-500':r.report.status==='CRITICAL'?'bg-red-400':r.report.status==='WARNING'?'bg-amber-400':r.report.status==='STABLE'?'bg-emerald-500':'bg-slate-500')} style={{height:valid(r)?Math.max(1,value(r)/max*100)+'%':'3%'}}/>)}
  </div><div className="flex justify-between gap-2 text-xs text-slate-400"><span>{new Date(rows[0].created_at).toLocaleDateString()}</span><span>{new Date(rows[rows.length-1].created_at).toLocaleDateString()}</span></div></div>}
  <p className="text-xs text-slate-400">Stored API reports, chronological record order, not a continuous time axis. Scale 0–{max}. Green stable, amber warning, red critical; gray unknown or unavailable.</p>
 </section>;
}
