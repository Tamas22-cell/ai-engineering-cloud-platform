export const driftFields=['faithfulness','answer_relevancy','hallucination_rate','latency_ms','throughput'];
export function parseDriftMetrics(values){
 return Object.fromEntries(driftFields.map(key=>{
  const raw=values[key];
  const value=typeof raw==='string'&&raw.trim()?Number(raw):NaN;
  if(!Number.isFinite(value)||(key==='latency_ms'||key==='throughput'?value<=0:value<0||value>1))throw Error('Invalid '+key+' measurement');
  return [key,value];
 }));
}
