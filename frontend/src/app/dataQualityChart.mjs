export function columnQuality(profile, metric, order='worst') {
  if (!['missing','complete','unique'].includes(metric)) throw new Error('Unsupported quality metric');
  const rows=profile.rows;
  if (!Number.isSafeInteger(rows)||rows<1) return [];
  const result=profile.columns.map(c=>{
    const present=rows-c.missing;
    const valid=Number.isSafeInteger(c.missing)&&c.missing>=0&&c.missing<=rows&&Number.isSafeInteger(c.unique)&&c.unique>=0&&c.unique<=present;
    const value=!valid?null:metric==='missing'?c.missing/rows*100:metric==='complete'?present/rows*100:present?c.unique/present*100:null;
    return {name:c.name,value,missing:c.missing,unique:c.unique};
  });
  if(order==='source')return result;
  return result.sort((a,b)=>a.value===null?b.value===null?0:1:b.value===null?-1:metric==='missing'?b.value-a.value:a.value-b.value);
}
export function qualitySummary(profile){
  const total=profile.rows*profile.columns.length;
  const missing=profile.columns.reduce((sum,c)=>sum+c.missing,0);
  return {total,missing,completeness:total?100*(total-missing)/total:null,duplicateRate:profile.rows?100*profile.duplicateRows/profile.rows:null};
}
