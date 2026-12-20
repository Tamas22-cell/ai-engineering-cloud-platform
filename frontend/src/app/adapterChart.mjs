export function adapterGroups(reports){
 const groups=new Map();
 for(const r of reports){
  const key=JSON.stringify([r.base_model_id,r.evaluation_dataset_id,r.evaluator_id,r.evaluation_performed_by_this_module]);
  if(!groups.has(key))groups.set(key,{key,label:[r.base_model_id,r.evaluation_dataset_id,r.evaluator_id,r.evaluation_performed_by_this_module?'Module evaluation':'External evaluation'].join(' · '),reports:[]});
  groups.get(key).reports.push(r);
 }
 return [...groups.values()];
}
export function adapterPoints(reports,metric){
 return reports.map(r=>({id:r.report_sha256,method:r.method,value:Object.hasOwn(r.metrics,metric)&&typeof r.metrics[metric]==='number'&&Number.isFinite(r.metrics[metric])?r.metrics[metric]:null}));
}
export function timingStats(values){
 const sorted=values.filter(v=>typeof v==='number'&&Number.isFinite(v)&&v>=0).sort((a,b)=>a-b);
 return {count:sorted.length,missing:values.length-sorted.length,median:sorted.length?(sorted[Math.floor((sorted.length-1)/2)]+sorted[Math.floor(sorted.length/2)])/2:null,p95:sorted.length?sorted[Math.ceil(sorted.length*.95)-1]:null,max:sorted.length?sorted[sorted.length-1]:null};
}
