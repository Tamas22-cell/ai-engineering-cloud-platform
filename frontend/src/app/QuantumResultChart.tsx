'use client';
import {quantumSeries} from './quantumChart.mjs';
export default function QuantumResultChart({id,result}:{id:string;result:Record<string,unknown>}){
 const groups=quantumSeries(id,result);
 return <div className="mt-4 space-y-4">{groups.map(g=>{
  const probability=g.kind==='probability';
  const low=Math.min(0,...g.points.map(p=>p.value));
  const high=Math.max(probability?1:0,...g.points.map(p=>p.value));
  const span=high-low||1;
  const zero=(0-low)/span*100;
  return <section key={g.title} className="space-y-2 rounded-lg bg-black/20 p-3">
   <h4 className="text-sm font-semibold text-violet-300">{g.title}</h4>
   {g.points.map(p=>{
    const pos=(p.value-low)/span*100;
    return <div key={p.label}><div className="flex flex-wrap justify-between gap-1 text-xs"><span>{p.label}</span><strong>{probability?(p.value*100).toFixed(2)+'%':p.value.toFixed(5)}</strong></div>
    <div role="img" aria-label={p.label+': '+p.value+' '+(probability?'fraction':g.unit)} className="relative mt-1 h-3 rounded bg-slate-800"><div className="absolute inset-y-0 rounded bg-violet-400" style={{left:Math.min(zero,pos)+'%',width:Math.abs(pos-zero)+'%'}}/><div className="absolute inset-y-0 w-px bg-slate-300" style={{left:'min(calc(100% - 1px), '+zero+'%)'}}/></div></div>;
   })}
   <p className="text-xs text-slate-400">{probability?'Scale: 0–100%':'Scale: '+low.toPrecision(4)+' to '+high.toPrecision(4)+' '+g.unit}. Simulator output, not hardware measurements.</p>
  </section>;
 })}</div>;
}
