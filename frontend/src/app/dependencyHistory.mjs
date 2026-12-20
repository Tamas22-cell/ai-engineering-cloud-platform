export function appendDependencySample(history,sample,limit=30){
 return [...history,sample].slice(-limit);
}
export function dependencySummary(history){
 const successful=history.filter(s=>s.ok);
 const latencies=history.map(s=>s.ms).filter(v=>typeof v==='number'&&Number.isFinite(v)&&v>=0).sort((a,b)=>a-b);
 return {total:history.length,successful:successful.length,failed:history.length-successful.length,redisConnected:successful.filter(s=>s.redis==='connected').length,langfuseConfigured:successful.filter(s=>s.langfuse==='configured').length,p95:latencies.length?latencies[Math.ceil(latencies.length*.95)-1]:null};
}
