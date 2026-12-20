export function parseApprovalRecords(value){
 if(!Array.isArray(value)||value.length>50)throw Error('Invalid approval list');
 const seen=new Set();
 return value.map(row=>{
  if(!row||typeof row!=='object'||['approval_id','task','risk_level','status','created_at','expires_at'].some(k=>typeof row[k]!=='string'||!row[k].trim())||!Number.isFinite(Date.parse(row.created_at))||!Number.isFinite(Date.parse(row.expires_at))||seen.has(row.approval_id)||(row.consumed_at!=null&&(typeof row.consumed_at!=='string'||!Number.isFinite(Date.parse(row.consumed_at)))))throw Error('Invalid approval record');
  seen.add(row.approval_id);
  return {approval_id:row.approval_id,task:row.task,risk_level:row.risk_level,status:row.status,created_at:row.created_at,expires_at:row.expires_at,consumed_at:row.consumed_at??null};
 });
}
