const stages=['planner','retriever','synthesizer','reviewer'];
export function ragStageSummary(timings){
 const rows=stages.map(label=>({label,ms:typeof timings?.[label]==='number'&&Number.isFinite(timings[label])&&timings[label]>=0?timings[label]:null}));
 const valid=rows.filter(r=>r.ms!==null);
 const total=valid.reduce((sum,r)=>sum+r.ms,0);
 const max=valid.length?Math.max(...valid.map(r=>r.ms)):null;
 return {rows:rows.map(r=>({...r,share:r.ms===null||total===0?null:r.ms/total*100})),total:valid.length?total:null,measured:valid.length,slowest:max===null?[]:valid.filter(r=>r.ms===max).map(r=>r.label)};
}
export function tokenBreakdown(usage){
 if(usage?.measured===false)return {input:null,output:null,total:null,consistent:null};
 const valid=v=>Number.isSafeInteger(v)&&v>=0;
 const input=valid(usage?.input_tokens)?usage.input_tokens:null;
 const output=valid(usage?.output_tokens)?usage.output_tokens:null;
 const total=valid(usage?.total_tokens)?usage.total_tokens:null;
 return {input,output,total,consistent:input===null||output===null||total===null?null:input+output===total};
}
