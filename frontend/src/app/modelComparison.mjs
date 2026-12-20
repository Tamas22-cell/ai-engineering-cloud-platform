export function comparisonPoints(runs,metric){
 if(!['mae','rmse','r2'].includes(metric))return [];
 const versions=new Set(runs.map(r=>r.datasetVersion));
 if(versions.size!==1||runs.some(r=>!r.datasetVersion))return [];
 return runs.map(r=>({id:r.id,value:typeof r[metric]==='number'&&Number.isFinite(r[metric])&&(metric==='r2'||r[metric]>=0)?r[metric]:null})).sort((a,b)=>a.value===null?b.value===null?0:1:b.value===null?-1:metric==='r2'?b.value-a.value:a.value-b.value);
}
export function signedBarScale(points){
 const values=points.flatMap(p=>p.value===null?[]:[p.value]);
 const min=Math.min(0,...values),max=Math.max(0,...values);
 const span=max-min||1;
 return {zero:-min/span*100,bars:points.map(p=>({id:p.id,value:p.value,left:p.value===null?0:(Math.min(0,p.value)-min)/span*100,width:p.value===null?0:Math.abs(p.value)/span*100}))};
}
