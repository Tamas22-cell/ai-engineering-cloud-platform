export function dailyUsagePoints(rows, metric) {
  if (!['requests','tokens','cost','coverage'].includes(metric)) throw new Error('Unsupported metric');
  return [...rows].sort((a,b)=>a.date.localeCompare(b.date)).map(row=>{
    const validCounts=Number.isSafeInteger(row.requests)&&row.requests>=0&&Number.isSafeInteger(row.priced_requests)&&row.priced_requests>=0&&row.priced_requests<=row.requests;
    const cost=typeof row.estimated_cost_usd==='string'&&row.estimated_cost_usd.trim()?Number(row.estimated_cost_usd):NaN;
    let value=null;
    if(metric==='requests'&&validCounts)value=row.requests;
    if(metric==='tokens'&&Number.isSafeInteger(row.tokens)&&row.tokens>=0)value=row.tokens;
    if(metric==='cost'&&validCounts&&row.requests===row.priced_requests&&Number.isFinite(cost)&&cost>=0)value=cost;
    if(metric==='coverage'&&validCounts&&row.requests>0)value=100*row.priced_requests/row.requests;
    return {date:row.date,value};
  });
}
