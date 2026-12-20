import { scalingMetrics } from './operationalMetrics.mjs';
export const metrics=Object.freeze({
  throughput:'Throughput (tokens/s)', p50:'P50 latency (s)', p95:'P95 latency (s)', p99:'P99 latency (s)', ttft:'Time to first token (ms)', speedup:'Speedup (×)', efficiency:'Scaling efficiency (%)', errors:'Error rate (%)',
});
export function benchmarkPoints(results,metric){
  if(!Object.hasOwn(metrics,metric))throw new Error('Unsupported benchmark metric');
  const baseline=results.find(r=>r.concurrency===1)?.throughput_tokens_per_second??0;
  return [...results].sort((a,b)=>a.concurrency-b.concurrency).map(r=>{
    const values={throughput:r.throughput_tokens_per_second,p50:r.latency_p50,p95:r.latency_p95,p99:r.latency_p99,ttft:r.average_ttft_ms,errors:r.error_rate_percent,...scalingMetrics(r.throughput_tokens_per_second,baseline,r.concurrency)};
    const value=values[metric];
    return {concurrency:r.concurrency,value:typeof value==='number'&&Number.isFinite(value)&&value>=0?value:null};
  });
}
