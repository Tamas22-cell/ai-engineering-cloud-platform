const positive=v=>typeof v==='number'&&Number.isFinite(v)&&v>0;
export function parsePerformanceReport(value){
 if(!value||typeof value!=='object'||typeof value.model!=='string'||!value.model.trim()||typeof value.engine!=='string'||!value.engine.trim()||typeof value.timestamp!=='string'||!Number.isFinite(Date.parse(value.timestamp))||!Array.isArray(value.results)||!value.results.length||value.results.length>100)throw Error('Invalid benchmark metadata');
 const seen=new Set();
 const results=value.results.map(r=>{
  if(!r||!Number.isSafeInteger(r.concurrency)||r.concurrency<1||seen.has(r.concurrency)||!Number.isSafeInteger(r.requests)||r.requests<1||!Number.isSafeInteger(r.successful)||r.successful<0||!Number.isSafeInteger(r.failed)||r.failed<0||r.successful+r.failed!==r.requests)throw Error('Invalid benchmark row');
  seen.add(r.concurrency);
  return {concurrency:r.concurrency,requests:r.requests,successful:r.successful,failed:r.failed,latency_ms:positive(r.latency_p95)&&positive(r.latency_p95*1000)?r.latency_p95*1000:null,throughput:positive(r.throughput_tokens_per_second)?r.throughput_tokens_per_second:null};
 });
 return {model:value.model,engine:value.engine,timestamp:value.timestamp,results};
}
export function comparePerformanceReports(baseline,current,concurrency){
 if(baseline.model!==current.model||baseline.engine!==current.engine)throw Error('Model or inference engine differs');
 if(Date.parse(current.timestamp)<=Date.parse(baseline.timestamp))throw Error('Current report must be newer than baseline');
 const a=baseline.results.find(r=>r.concurrency===concurrency),b=current.results.find(r=>r.concurrency===concurrency);
 if(!a||!b||a.requests!==b.requests)throw Error('Matching concurrency and request count required');
 if(a.failed||b.failed||a.latency_ms===null||b.latency_ms===null||a.throughput===null||b.throughput===null)throw Error('Comparison requires complete successful measurements in both runs');
 const metrics=[{label:'P95 latency (ms)',baseline:a.latency_ms,current:b.latency_ms,degradation:Math.max(0,(b.latency_ms-a.latency_ms)/a.latency_ms),threshold:.25},{label:'Throughput (tokens/s)',baseline:a.throughput,current:b.throughput,degradation:Math.max(0,(a.throughput-b.throughput)/a.throughput),threshold:.20}].map(m=>({...m,status:m.degradation>=2*m.threshold-1e-12?'CRITICAL':m.degradation>=m.threshold-1e-12?'WARNING':'STABLE'}));
 return {metrics,status:metrics.some(m=>m.status==='CRITICAL')?'CRITICAL':metrics.some(m=>m.status==='WARNING')?'WARNING':'STABLE',score:Math.min(100,50*Math.max(...metrics.map(m=>m.degradation/m.threshold)))};
}
