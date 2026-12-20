export function workflowStagePoints(runs,limit,status='all'){
 const eligible=runs.filter(r=>Number.isFinite(Date.parse(r.created_at))&&(status==='all'||r.status===status)).sort((a,b)=>Date.parse(a.created_at)-Date.parse(b.created_at)).slice(-limit);
 const stages=[...new Set(eligible.flatMap(r=>Object.keys(r.step_timings??{})))].sort();
 return {stages,rows:eligible.map(r=>({id:r.id,at:r.created_at,status:r.status,values:stages.map(stage=>{const v=r.step_timings?.[stage];return typeof v==='number'&&Number.isFinite(v)&&v>=0?v:null;})}))};
}
