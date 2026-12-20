export function approvalBreakdown(records,now){
 const counts={PENDING:0,APPROVED:0,REJECTED:0,CONSUMED:0,EXPIRED:0,UNKNOWN:0};
 for(const r of records){
  const expires=Date.parse(r.expires_at);
  const status=r.consumed_at?'CONSUMED':!Number.isFinite(expires)?'UNKNOWN':expires<=now?'EXPIRED':['PENDING','APPROVED','REJECTED'].includes(r.status)?r.status:'UNKNOWN';
  counts[status]++;
 }
 return Object.entries(counts).map(([label,count])=>({label,count}));
}
export function fixtureBreakdown(results){
 const matched=results.filter(r=>r.passed===true).length;
 return [{label:'Matched',count:matched},{label:'Not matched',count:results.length-matched}];
}
export function promptVersionPoints(versions){
 return [...versions].sort((a,b)=>a.version-b.version).map(v=>({version:v.version,characters:Array.from(v.template).length,active:v.is_active===true}));
}
