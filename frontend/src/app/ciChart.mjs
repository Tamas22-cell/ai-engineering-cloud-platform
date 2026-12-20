export function ciSummary(runs){
 const counts={success:0,failure:0,pending:0,other:0};
 for(const r of runs){
  if(r.status!=='completed')counts.pending++;
  else if(r.conclusion==='success')counts.success++;
  else if(r.conclusion==='failure')counts.failure++;
  else counts.other++;
 }
 const completed=counts.success+counts.failure+counts.other;
 return {...counts,total:runs.length,completed,successRate:completed?100*counts.success/completed:null};
}
export function ciFilter(runs,event,branch){
 return runs.filter(r=>(event==='all'||r.event===event)&&(branch==='all'||r.head_branch===branch));
}
