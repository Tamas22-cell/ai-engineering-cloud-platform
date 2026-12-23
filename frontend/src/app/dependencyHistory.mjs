const redisStates = ['connected','disconnected'];
const langfuseStates = ['configured','not_configured'];

export function parseIntegrationHealth(value) {
 if (!value || typeof value !== 'object' ||
     !redisStates.includes(value.redis) || !langfuseStates.includes(value.langfuse)) {
   throw new Error('Unexpected health response');
 }
 return {redis:value.redis,langfuse:value.langfuse};
}

function validSample(s) {
 return s && typeof s.at==='string' && Number.isFinite(Date.parse(s.at)) &&
   typeof s.ms==='number' && Number.isFinite(s.ms) && s.ms>=0 &&
   typeof s.ok==='boolean' &&
   (s.ok ? redisStates.includes(s.redis) && langfuseStates.includes(s.langfuse)
         : s.redis===undefined && s.langfuse===undefined);
}

export function appendDependencySample(history,sample,limit=30){
 if(!Number.isSafeInteger(limit)||limit<1||limit>30)throw new Error('Invalid history limit');
 if(!validSample(sample))throw new Error('Invalid dependency sample');
 return [...history.filter(validSample),{...sample}].slice(-limit);
}

export function dependencySummary(history){
 const valid=history.filter(validSample);
 const successful=valid.filter(s=>s.ok);
 const latencies=valid.map(s=>s.ms).sort((a,b)=>a-b);
 return {total:valid.length,successful:successful.length,failed:valid.length-successful.length,redisConnected:successful.filter(s=>s.redis==='connected').length,langfuseConfigured:successful.filter(s=>s.langfuse==='configured').length,p95:latencies.length?latencies[Math.ceil(latencies.length*.95)-1]:null};
}
